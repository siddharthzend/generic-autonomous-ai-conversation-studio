from agents.personality_builder import ConversationConfig
from agents.prompts import format_history
from monitoring.quality_monitor import QualityMonitor
from monitoring.discovery_engine import DiscoveryEngine
from agents.prompts import enforce_word_limit


def test_history_format_and_quality():
    messages = [{"speaker": "Agent A", "content": "What is justice?"}]
    assert "Agent A: What is justice?" in format_history(messages)
    quality = QualityMonitor().evaluate(messages)
    assert 0 <= quality["repetition"] <= 100


def test_discovery_engine_finds_generic_topic():
    engine = DiscoveryEngine()
    discoveries = engine.discover(
        [{"id": 1, "speaker": "Agent A", "content": "Consider the ethics of this choice."}]
    )
    assert discoveries
    assert discoveries[0]["topic"] == "Ethics"


def test_message_word_limit():
    text = " ".join(f"word{i}" for i in range(80))
    limited = enforce_word_limit(text)
    assert len(limited.split()) <= 30
