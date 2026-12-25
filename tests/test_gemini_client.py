from types import SimpleNamespace

from services.gemini_client import GeminiClient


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
