import asyncio

from orchestration.graph import AutonomousConversationGraph
from agents.personality_builder import AgentConfig, ConversationConfig
from config.settings import Settings
from orchestration.controller import ConversationController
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
