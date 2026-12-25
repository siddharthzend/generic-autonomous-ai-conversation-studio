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


def test_mysql_initialize_adds_missing_columns_with_an_open_cursor():
    executed = []

    class Cursor:
        closed = False

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.closed = True

        def execute(self, sql, *args):
            assert not self.closed
            executed.append(sql)

        def fetchall(self):
            return [{"Field": "id"}]

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def cursor(self):
            return Cursor()

    repository = UserInputRepository(
        Settings(mysql_host="db", mysql_user="user", mysql_password="secret")
    )
    repository._connect = lambda database=None: Connection()
    repository.initialize()

    assert any("ADD COLUMN document_mime" in sql for sql in executed)


def test_mysql_repository_is_disabled_without_credentials():
    settings = Settings(
        mysql_host="",
        mysql_user="",
        mysql_password="",
    )
    assert not UserInputRepository(settings).enabled
