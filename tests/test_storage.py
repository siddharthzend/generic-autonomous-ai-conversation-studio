from storage.database import ConversationDatabase
from config.settings import Settings
from storage.mysql_repository import UserInputRepository


def test_create_message_history_and_bookmark(tmp_path):
    db = ConversationDatabase(tmp_path / "test.db")
    session_id = db.create_session({"agent_a": {"name": "A"}, "agent_b": {"name": "B"}})
    message_id = db.add_message(session_id, "Agent A", "Hello", "gemini-3.8-flash", 10, 5)
    db.set_bookmark(message_id, True)

    session = db.get_session(session_id)
    assert session["configuration"]["agent_a"]["name"] == "A"
    assert session["messages"][0]["content"] == "Hello"
    assert session["messages"][0]["bookmarked"] == 1


def test_new_sessions_do_not_share_messages(tmp_path):
    db = ConversationDatabase(tmp_path / "test.db")
    first = db.create_session({"agent_a": {}, "agent_b": {}})
    second = db.create_session({"agent_a": {}, "agent_b": {}})
    db.add_message(first, "Agent A", "Only in first", "gemini-3.8-flash", 1, 1)

    assert db.get_messages(first)
    assert db.get_messages(second) == []


def test_mysql_repository_is_disabled_without_credentials():
    settings = Settings(
        mysql_host="",
        mysql_user="",
        mysql_password="",
    )
    assert not UserInputRepository(settings).enabled
