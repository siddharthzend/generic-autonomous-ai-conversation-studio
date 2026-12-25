import asyncio
from types import SimpleNamespace

from config.settings import Settings
from services.gemini_client import GeminiClient


def test_long_reply_is_kept_and_thinking_tokens_are_billed():
    async def generate_content(**kwargs):
        usage = SimpleNamespace(
            prompt_token_count=10, candidates_token_count=20, thoughts_token_count=300
        )
        return SimpleNamespace(text="word " * 100, usage_metadata=usage)

    client = GeminiClient(Settings(google_api_key=""))
    client._client = SimpleNamespace(
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    )

    text, input_tokens, output_tokens = asyncio.run(
        client.generate("model", "system", [], "prompt", word_limit=None)
    )

    assert len(text.split()) == 100
    assert (input_tokens, output_tokens) == (10, 320)


def test_extract_text_falls_back_to_candidate_parts():
    response = SimpleNamespace(
        text=None,
        candidates=[
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[SimpleNamespace(text="  A short  "), SimpleNamespace(text="response.  ")]
                )
            )
        ],
    )
    assert GeminiClient._extract_text(response) == "A short response."
