from typing import Literal, TypedDict


class ConversationState(TypedDict, total=False):
    session_id: str
    messages: list[dict]
    speaker: Literal["A", "B"]
