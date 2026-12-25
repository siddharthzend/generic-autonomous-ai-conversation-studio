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
    ) -> tuple[str, int, int]:
        if not self._client:
            raise GeminiError(
                "GOOGLE_API_KEY is not configured. Add it to the workspace .env file."
            )
        contents = (
            f"Conversation context:\n{format_history(history, self.settings.max_context_messages)}\n\n"
            f"{user_prompt}"
        )
        try:
            response = await self._client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    max_output_tokens=max_output_tokens or self.settings.max_output_tokens,
                ),
            )
        except Exception as exc:
            raise GeminiError(f"Gemini request failed for model '{model}': {exc}") from exc

        text = enforce_word_limit(response.text or "", 30)
        if not text:
            raise GeminiError(f"Gemini returned an empty response for model '{model}'.")
        usage = getattr(response, "usage_metadata", None)
        input_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        return text, input_tokens, output_tokens
