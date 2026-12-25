from __future__ import annotations

import asyncio
import threading
import io
from datetime import datetime, timezone
from typing import Callable

from agents.personality_builder import (
    AgentConfig,
    ConversationConfig,
    build_system_prompt,
    discussion_style_instruction,
)
from agents.prompts import opening_generation_prompt, format_history
from agents.prompts import enforce_word_limit
from config.settings import Settings
from monitoring.discovery_engine import DiscoveryEngine
from monitoring.quality_monitor import QualityMonitor
from orchestration.graph import AutonomousConversationGraph
from orchestration.state import ConversationState
from services.gemini_client import GeminiClient, GeminiError
from services.model_registry import MODEL_REGISTRY
from services.token_tracker import CostMonitor
from storage.database import ConversationDatabase
from storage.mysql_repository import (
    MySQLRepositoryError,
    UserInputRepository,
)


class UsageLimitError(RuntimeError):
    pass


class ConversationController:
    def __init__(
        self,
        settings: Settings,
        database: ConversationDatabase,
        agent_a: AgentConfig,
        agent_b: AgentConfig,
        conversation: ConversationConfig,
        on_update: Callable[[dict], None],
        on_error: Callable[[str], None],
        discussion_mode: str = "topic",
        document_bytes: bytes | None = None,
        document_mime: str = "",
        client_id: str = "",
    ) -> None:
        self.client_id = client_id
        self.revised_document: bytes | None = None
        self.settings = settings
        self.database = database
        self.agent_a = agent_a
        self.agent_b = agent_b
        self.conversation = conversation
        self.on_update = on_update
        self.on_error = on_error
        self.client = GeminiClient(settings)
        self.cost = CostMonitor(settings.session_budget_usd, settings.daily_budget_usd)
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.session_id: str | None = None
        self.quality = QualityMonitor()
        self.discovery = DiscoveryEngine()
        self.running = False
        self.loop: asyncio.AbstractEventLoop | None = None
        self.current_task: asyncio.Task | None = None
        self.mysql_inputs = UserInputRepository(settings)
        self.mysql_input_error: str = ""
        self.discussion_mode = discussion_mode
        self.document_bytes = document_bytes
        self.document_mime = document_mime
        self.opening_prepared = False

    def _check_budget(self) -> None:
        if not self.cost.can_generate():
            raise UsageLimitError("This discussion reached its spending limit.")
        if self.database.spent_today() >= self.settings.daily_budget_usd:
            raise UsageLimitError(
                "Today's spending limit for this app is reached. Please try again tomorrow."
            )

    async def _generate(self, *args, **kwargs) -> tuple[str, int, int]:
        self._check_budget()
        return await self.client.generate(*args, **kwargs)

    def start(self) -> str:
        self._check_budget()
        limit = self.settings.max_discussions_per_user
        if self.client_id and self.database.sessions_today(self.client_id) >= limit:
            raise UsageLimitError(
                f"You have used all {limit} discussions for today. Please try again tomorrow."
            )
        self.stop_event.clear()
        self.pause_event.clear()
        configuration = {
            "agent_a": self.agent_a.model_dump(),
            "agent_b": self.agent_b.model_dump(),
            "conversation": self.conversation.model_dump(),
        }
        self.session_id = self.database.create_session(configuration, self.client_id)
        if self.mysql_inputs.enabled:
            try:
                self.mysql_inputs.initialize()
                self.mysql_inputs.save(
                    self.session_id,
                    self.discussion_mode,
                    self.conversation,
                    self.agent_a,
                    self.agent_b,
                    self.document_bytes,
                    self.document_mime,
                    self.conversation.document_name,
                )
            except MySQLRepositoryError as exc:
                self.mysql_input_error = str(exc)
                self.on_error(
                    f"Conversation started, but MySQL input storage failed: {exc}"
                )
        self.database.update_session(
            self.session_id,
            status="running",
            current_speaker="Starting conversation",
            last_error="",
        )
        if not self.conversation.auto_generate_opening:
            opening = (
                self.conversation.opening_question
                or self.conversation.opening_statement
                or f"Let us discuss: {self.conversation.topic or 'an interesting topic'}"
            )
            opening = enforce_word_limit(opening, 30)
            self.database.add_message(
                self.session_id,
                "Agent A",
                opening,
                self.agent_a.model,
                0,
                0,
            )
            self.database.update_session(
                self.session_id,
                current_speaker="Agent A opening displayed; requesting Agent B response",
            )
            self.opening_prepared = True
        self.running = True
        self.thread = threading.Thread(
            target=self._run,
            name=f"conversation-{self.session_id}",
            daemon=True,
        )
        self.thread.start()
        return self.session_id

    def pause(self) -> None:
        self.pause_event.set()
        if self.session_id:
            self.database.update_session(self.session_id, status="paused")

    def resume(self) -> None:
        self.pause_event.clear()
        if self.session_id:
            self.database.update_session(self.session_id, status="running")

    def stop(self) -> None:
        self.stop_event.set()
        self.running = False
        if self.loop and self.current_task:
            try:
                self.loop.call_soon_threadsafe(self.current_task.cancel)
            except RuntimeError:
                pass
        if self.session_id:
            self.database.update_session(
                self.session_id, status="stopped", current_speaker=""
            )

    def duplicate(self, configuration: dict) -> None:
        self.agent_a = AgentConfig(**configuration["agent_a"])
        self.agent_b = AgentConfig(**configuration["agent_b"])
        self.conversation = ConversationConfig(**configuration["conversation"])

    def _run(self) -> None:
        asyncio.run(self._async_run())

    async def _async_run(self) -> None:
        self.loop = asyncio.get_running_loop()
        self.current_task = asyncio.current_task()
        if not self.client.configured:
            self.running = False
            self.on_error("GOOGLE_API_KEY is not configured.")
            if self.session_id:
                self.database.update_session(self.session_id, status="error")
                self.database.update_session(
                    self.session_id, last_error="GOOGLE_API_KEY is not configured."
                )
            return

        try:
            if not self.opening_prepared and self.conversation.auto_generate_opening:
                if self.session_id:
                    self.database.update_session(
                        self.session_id,
                        current_speaker="Generating Agent A opening question with Gemini",
                    )
                opening_prompt = opening_generation_prompt(
                    build_system_prompt(
                        self.agent_a,
                        "Agent A",
                        self.conversation.discussion_style,
                    ),
                    self.conversation,
                )
                opening, input_tokens, output_tokens = await self._generate(
                    self.agent_a.model,
                    build_system_prompt(
                        self.agent_a,
                        "Agent A",
                        self.conversation.discussion_style,
                    ),
                    [],
                    opening_prompt,
                )
            elif not self.opening_prepared:
                if self.session_id:
                    self.database.update_session(
                        self.session_id,
                        current_speaker="Agent A opening prepared; requesting Agent B response",
                    )
                opening = (
                    self.conversation.opening_question
                    or self.conversation.opening_statement
                    or f"Let us discuss: {self.conversation.topic or 'an interesting topic'}"
                )
                input_tokens = output_tokens = 0

            if not self.opening_prepared:
                if self.stop_event.is_set():
                    return
                await self._add_message("Agent A", opening, self.agent_a.model, input_tokens, output_tokens)

            state: ConversationState = {
                "session_id": self.session_id or "",
                "messages": self.database.get_messages(self.session_id or ""),
                "speaker": "A",
            }
            for turn_index in range(2):
                if self.stop_event.is_set():
                    break
                while self.pause_event.is_set() and not self.stop_event.is_set():
                    await asyncio.sleep(0.2)
                state["messages"] = self.database.get_messages(self.session_id or "")
                await self._generate_b(state)
                state["messages"] = self.database.get_messages(self.session_id or "")
                await self._generate_a(state)

            if not self.stop_event.is_set():
                state["messages"] = self.database.get_messages(self.session_id or "")
                await self._generate_b(state)

            if not self.stop_event.is_set():
                await self._produce_document_and_advice(state)
        except UsageLimitError as exc:
            self.running = False
            self.on_error(str(exc))
            if self.session_id:
                self.database.update_session(
                    self.session_id,
                    status="budget_limit",
                    current_speaker="",
                    last_error=str(exc),
                )
        except GeminiError as exc:
            self.running = False
            self.on_error(str(exc))
            if self.session_id:
                self.database.update_session(
                    self.session_id,
                    status="error",
                    current_speaker="",
                    last_error=str(exc),
                )
        except asyncio.CancelledError:
            if self.session_id:
                self.database.update_session(self.session_id, status="stopped")

    async def _generate_a(self, state: ConversationState) -> dict:
        if self.session_id:
            self.database.update_session(
                self.session_id,
                current_speaker=f"Gemini request active for Agent A ({self.agent_a.model})",
            )
        document_context = ""
        if self.conversation.document_text:
            document_context = (
                "\nDocument context:\n"
                f"Document name: {self.conversation.document_name}\n"
                f"{self.conversation.document_text[:12000]}"
            )
        text, input_tokens, output_tokens = await self._generate(
            self.agent_a.model,
            build_system_prompt(
                self.agent_a,
                "Agent A",
                self.conversation.discussion_style,
            ),
            state["messages"],
            "Continue the conversation naturally. Respond to the latest message, then decide the next meaningful development."
            + f"\nActive discussion style: {discussion_style_instruction(self.conversation.discussion_style)}"
            + "\nObey that style exactly. Do not silently switch tone or personality."
            + document_context,
        )
        text = enforce_word_limit(text, 30)
        return await self._prepare_message("Agent A", text, self.agent_a.model, input_tokens, output_tokens)

    async def _generate_b(self, state: ConversationState) -> dict:
        if self.session_id:
            self.database.update_session(
                self.session_id,
                current_speaker=f"Gemini request active for Agent B ({self.agent_b.model})",
            )
        document_context = ""
        if self.conversation.document_text:
            document_context = (
                "\nDocument context:\n"
                f"Document name: {self.conversation.document_name}\n"
                f"{self.conversation.document_text[:12000]}"
            )
        text, input_tokens, output_tokens = await self._generate(
            self.agent_b.model,
            build_system_prompt(
                self.agent_b,
                "Agent B",
                self.conversation.discussion_style,
            ),
            state["messages"],
            "Continue the conversation naturally in response to Agent A."
            + f"\nActive discussion style: {discussion_style_instruction(self.conversation.discussion_style)}"
            + "\nObey that style exactly. Do not silently switch tone or personality."
            + document_context,
        )
        text = enforce_word_limit(text, 30)
        return await self._prepare_message("Agent B", text, self.agent_b.model, input_tokens, output_tokens)

    async def _produce_document_and_advice(
        self,
        state: ConversationState,
    ) -> None:
        if self.stop_event.is_set():
            return
        if self.session_id:
            self.database.update_session(
                self.session_id,
                current_speaker="Preparing document revisions and final expert advice",
            )

        revised_text = ""
        revised_document = None
        if self.discussion_mode == "document" and self.conversation.document_text:
            revision_prompt = (
                "Using only the uploaded document and conversation, produce a revised, "
                "clear, well-structured document. Preserve its purpose and facts, apply "
                "the strongest agreed improvements, correct contradictions, and clearly "
                "write a practical final version. Return the complete revised document, "
                "without a preface or explanation. Use plain text without markdown, "
                "and keep the document's original language.\n\n"
                f"Original document:\n{self.conversation.document_text[:12000]}\n\n"
                f"Discussion:\n{format_history(state['messages'], 24)}"
            )
            revised_text, input_tokens, output_tokens = await self._generate(
                self.agent_a.model,
                "You are an expert document editor. Preserve accuracy and improve clarity.",
                state["messages"],
                revision_prompt,
                max_output_tokens=16384,
                word_limit=None,
            )
            revised_text = revised_text.strip()
            self._record_usage(self.agent_a.model, input_tokens, output_tokens)

            try:
                from docx import Document

                document = Document()
                document.add_heading("Revised Document", 0)
                for paragraph in revised_text.split("\n"):
                    text = paragraph.strip()
                    if text:
                        document.add_paragraph(text)
                buffer = io.BytesIO()
                document.save(buffer)
                revised_document = buffer.getvalue()
            except Exception:
                revised_document = revised_text.encode("utf-8")
            self.revised_document = revised_document

        expert_prompt = (
            "Review the complete conversation and produce final expert advice. "
            "Give one concise conclusion, the strongest recommendation, and a clear "
            "next action. Maximum 30 words."
        )
        # Thinking uses the same budget as the reply, so leave the default limit.
        advice, input_tokens, output_tokens = await self._generate(
            self.agent_b.model,
            "You are a senior expert providing a final, practical synthesis.",
            state["messages"],
            expert_prompt,
        )
        advice = enforce_word_limit(advice, 30)
        await self._add_message(
            "Expert Advisor",
            advice,
            self.agent_b.model,
            input_tokens,
            output_tokens,
        )

        if self.mysql_inputs.enabled:
            try:
                self.mysql_inputs.update_final_output(
                    self.session_id or "",
                    revised_text,
                    advice,
                    revised_document,
                )
            except MySQLRepositoryError as exc:
                self.mysql_input_error = str(exc)

        if self.session_id:
            self.database.update_session(
                self.session_id,
                status="stopped",
                current_speaker="Conversation complete",
                last_error=self.mysql_input_error,
            )
        self.running = False

    async def _prepare_message(
        self,
        speaker: str,
        content: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> dict:
        if self.stop_event.is_set():
            raise asyncio.CancelledError()
        await self._add_message(speaker, content, model, input_tokens, output_tokens)
        return self.database.get_messages(self.session_id or "")[-1]

    async def _add_message(
        self,
        speaker: str,
        content: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> None:
        if self.session_id is None:
            return
        self._record_usage(model, input_tokens, output_tokens)
        message_id = self.database.add_message(
            self.session_id,
            speaker,
            content,
            model,
            input_tokens,
            output_tokens,
        )
        messages = self.database.get_messages(self.session_id)
        quality = self.quality.evaluate(messages)
        discoveries = self.discovery.discover(messages)
        for discovery in discoveries:
            self.database.add_discovery(
                self.session_id,
                discovery["topic"],
                discovery["description"],
                int(discovery["message_id"] or message_id),
            )
        totals = self.database.get_session(self.session_id)
        self.on_update(
            {
                "messages": messages,
                "quality": quality,
                "session": totals,
                "cost": {
                    "session": self.cost.session.estimated_cost_usd,
                    "daily": self.cost.daily.estimated_cost_usd,
                    "input_tokens": self.cost.session.input_tokens,
                    "output_tokens": self.cost.session.output_tokens,
                },
            }
        )
        if self.session_id:
            self.database.update_session(
                self.session_id,
                current_speaker=f"Message received from {speaker}; preparing next turn",
                last_error="",
            )
        await asyncio.sleep(0.05)

    def _record_usage(self, model: str, input_tokens: int, output_tokens: int) -> None:
        self.cost.record(model, input_tokens, output_tokens)
        if self.session_id:
            session = self.database.get_session(self.session_id)
            if session:
                spec = MODEL_REGISTRY.get(model)
                call_cost = 0.0
                if spec:
                    call_cost = (
                        input_tokens * spec.input_cost_per_million
                        + output_tokens * spec.output_cost_per_million
                    ) / 1_000_000
                self.database.update_session(
                    self.session_id,
                    input_tokens=int(session["total_input_tokens"]) + input_tokens,
                    output_tokens=int(session["total_output_tokens"]) + output_tokens,
                    estimated_cost=float(session["estimated_cost"]) + call_cost,
                )
