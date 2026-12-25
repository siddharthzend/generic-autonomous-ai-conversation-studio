from pathlib import Path
from typing import Iterable

from storage.database import ConversationDatabase


class ConversationRepository:
    def __init__(self, database_path: Path) -> None:
        self.db = ConversationDatabase(database_path)
