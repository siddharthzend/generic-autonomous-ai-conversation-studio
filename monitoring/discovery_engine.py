import re
from typing import Iterable, Mapping


TOPIC_PATTERNS = [
    ("Ethics", ["ethic", "moral", "right", "wrong", "fair"]),
    ("Law and Justice", ["law", "justice", "court", "legal", "rights"]),
    ("Science", ["science", "research", "experiment", "hypothesis"]),
    ("Technology", ["technology", "software", "computer", "ai", "data"]),
    ("Psychology", ["psychology", "emotion", "behavior", "mental"]),
    ("Philosophy", ["philosophy", "meaning", "existence", "consciousness"]),
    ("Economics", ["econom", "market", "price", "business", "investment"]),
    ("Politics", ["government", "politic", "policy", "democracy"]),
    ("History", ["history", "historical", "past", "century"]),
    ("Society", ["society", "social", "community", "culture"]),
]


class DiscoveryEngine:
    def __init__(self) -> None:
        self.seen: set[str] = set()

    def discover(self, messages: Iterable[Mapping[str, object]]) -> list[dict]:
        rows = list(messages)
        discoveries = []
        if not rows:
            return discoveries
        latest = rows[-1]
        text = str(latest.get("content", "")).lower()
        for topic, terms in TOPIC_PATTERNS:
            if topic in self.seen:
                continue
            if any(re.search(rf"\b{re.escape(term)}\w*\b", text) for term in terms):
                discoveries.append(
                    {
                        "topic": topic,
                        "description": f"This message introduces or develops a {topic.lower()} theme.",
                        "message_id": latest.get("id"),
                    }
                )
                self.seen.add(topic)
        return discoveries
