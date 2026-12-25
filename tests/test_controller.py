import asyncio

import pytest

from orchestration.graph import AutonomousConversationGraph
from agents.personality_builder import AgentConfig, ConversationConfig
from config.settings import Settings
from orchestration.controller import ConversationController, UsageLimitError
from storage.database import ConversationDatabase


def test_graph_fallback_alternates_agents():
    async def generate_a(state):
        return {"speaker": "Agent A", "content": "A"}

    async def generate_b(state):
        return {"speaker": "Agent B", "content": "B"}

    graph = AutonomousConversationGraph(generate_a, generate_b)
    state = asyncio.run(
        graph.run_turn({"session_id": "test", "messages": [], "speaker": "A"})
    )
    assert [message["speaker"] for message in state["messages"]] == ["Agent B", "Agent A"]


@pytest.mark.parametrize(
    "limits, message",
    [
        ({"daily_budget_usd": 1.0}, "spending limit"),
        ({"daily_budget_usd": 100.0, "max_discussions_per_user": 1}, "all 1 discussions"),
    ],
)
def test_start_is_refused_after_usage_limit(tmp_path, limits, message):
    database = ConversationDatabase(tmp_path / "test.db")
    earlier = database.create_session({}, client_id="1.2.3.4")
    database.update_session(earlier, estimated_cost=1.5)
    controller = ConversationController(
        Settings(database_path=database.path, **limits),
        database,
        AgentConfig(),
        AgentConfig(),
        ConversationConfig(opening_question="Question"),
        lambda payload: None,
        lambda error: None,
        client_id="1.2.3.4",
    )

    with pytest.raises(UsageLimitError, match=message):
        controller.start()
    assert len(database.list_sessions()) == 1


def test_manual_start_displays_opening_immediately(tmp_path):
    database = ConversationDatabase(tmp_path / "test.db")
    settings = Settings(database_path=database.path)
    controller = ConversationController(
        settings,
        database,
        AgentConfig(),
        AgentConfig(),
        ConversationConfig(opening_question="First question"),
        lambda payload: None,
        lambda error: None,
    )
    session_id = controller.start()
    controller.stop()

    messages = database.get_messages(session_id)
    assert messages[0]["speaker"] == "Agent A"
    assert messages[0]["content"] == "First question"
