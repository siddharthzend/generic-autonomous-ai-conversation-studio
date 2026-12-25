from typing import Iterable, Mapping


def format_history(messages: Iterable[Mapping[str, object]], limit: int = 24) -> str:
    rows = list(messages)[-limit:]
    if not rows:
        return "Conversation has not begun."
    return "\n".join(
        f"{message.get('speaker', 'Unknown')}: {message.get('content', '')}"
        for message in rows
    )


def enforce_word_limit(text: str, limit: int = 30) -> str:
    words = str(text).split()
    if len(words) <= limit:
        return str(text).strip()
    return " ".join(words[:limit]).rstrip(" ,.;:!?") + "."


def opening_generation_prompt(agent_prompt: str, conversation) -> str:
    from agents.personality_builder import discussion_style_instruction

    document_context = ""
    if getattr(conversation, "document_text", ""):
        document_context = (
            "\nDocument name: "
            f"{getattr(conversation, 'document_name', 'Uploaded document')}\n"
            f"Document content:\n{conversation.document_text[:12000]}"
        )
    return (
        f"{agent_prompt}\n\n"
        "Keep the complete spoken opening at exactly or under 30 words. "
        "Generate exactly one opening question or statement that starts a natural conversation "
        "with the other participant. The opening must be directly grounded in the following configuration.\n"
        f"Initial topic: {conversation.topic or 'No fixed topic'}\n"
        f"Discussion objective: {conversation.objective or 'Open exploration'}\n"
        f"Scenario/context: {conversation.scenario or 'No additional context'}\n"
        f"Additional instructions: {conversation.additional_instructions or 'None'}\n"
        f"Selected discussion style: {discussion_style_instruction(getattr(conversation, 'discussion_style', 'neutral_calm_sensible'))}\n"
        f"{document_context}\n"
        "Return only the spoken opening. Do not label it or add quotation marks."
    )
