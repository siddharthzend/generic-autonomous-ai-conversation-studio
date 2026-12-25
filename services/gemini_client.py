from __future__ import annotations

from typing import Iterable, Mapping

from google import genai
from google.genai import types

from config.settings import Settings
from agents.prompts import format_history
from agents.prompts import enforce_word_limit


class GeminiError(RuntimeError):
    pass


class GeminiClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = None
        if settings.google_api_key:
            self._client = genai.Client(api_key=settings.google_api_key)

    @property
    def configured(self) -> bool:
        return self._client is not None

    async def generate(
        self,
        model: str,
        system_prompt: str,
        history: Iterable[Mapping[str, object]],
        user_prompt: str,
        max_output_tokens: int | None = None,
        word_limit: int | None = 30,
    ) -> tuple[str, int, int]:
        if not self._client:
            raise GeminiError(
                "GOOGLE_API_KEY is not configured. Add it to the workspace .env file."
            )
        contents = (
            f"Conversation context:\n{format_history(history, self.settings.max_context_messages)}\n\n"
            f"{user_prompt}"
        )
        last_error = ""
        input_tokens = output_tokens = 0
        for attempt in range(2):
            try:
                response = await self._client.aio.models.generate_content(
                    model=model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        max_output_tokens=max_output_tokens or self.settings.max_output_tokens,
                        temperature=0.7,
                        top_p=0.9,
                    ),
                )
            except Exception as exc:
                last_error = f"Gemini request failed for model '{model}': {exc}"
                continue

            # Thinking tokens are billed as output, including on empty attempts.
            usage = getattr(response, "usage_metadata", None)
            input_tokens += int(getattr(usage, "prompt_token_count", 0) or 0)
            output_tokens += int(getattr(usage, "candidates_token_count", 0) or 0)
            output_tokens += int(getattr(usage, "thoughts_token_count", 0) or 0)

            text = self._extract_text(response)
            if text and word_limit:
                text = enforce_word_limit(text, word_limit)
            if text:
                return text, input_tokens, output_tokens

            candidates = getattr(response, "candidates", None) or []
            finish_reasons = [
                str(getattr(candidate, "finish_reason", "unknown"))
                for candidate in candidates
            ]
            last_error = (
                f"Gemini returned an empty response for model '{model}'. "
                f"Finish reason: {', '.join(finish_reasons) or 'unknown'}"
            )

            contents = (
                f"{contents}\n\n"
                "Provide a short natural spoken response now. "
                "Do not output analysis or internal reasoning."
            )

        raise GeminiError(last_error)

    @staticmethod
    def _extract_text(response) -> str:
        try:
            text = (getattr(response, "text", "") or "").strip()
            if text:
                return text
        except Exception:
            pass

        candidates = getattr(response, "candidates", None) or []
        for candidate in candidates:
            content = getattr(candidate, "content", None)
            parts = getattr(content, "parts", None) or []
            text_parts = []
            for part in parts:
                part_text = getattr(part, "text", None)
                if part_text:
                    text_parts.append(str(part_text))
            if text_parts:
                return " ".join(" ".join(text_parts).split())
        return ""
