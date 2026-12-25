import re
from collections import Counter
from typing import Iterable, Mapping


class QualityMonitor:
    def evaluate(self, messages: Iterable[Mapping[str, object]]) -> dict:
        rows = list(messages)
        if not rows:
            return {
                "repetition": 100,
                "relevance": 100,
                "depth": 0,
                "diversity": 100,
                "summary": "Waiting for conversation",
            }
        texts = [str(row.get("content", "")) for row in rows]
        normalized = [re.sub(r"\W+", " ", text.lower()).strip() for text in texts]
        similarities = 0
        for left, right in zip(normalized, normalized[1:]):
            left_words = set(left.split())
            right_words = set(right.split())
            if left_words and right_words:
                union = left_words | right_words
                similarities += len(left_words & right_words) / len(union)
        repetition = max(0, 100 - int(similarities / max(1, len(normalized) - 1) * 100))
        words = [word for text in normalized for word in text.split()]
        vocabulary = len(set(words))
        diversity = min(100, int(vocabulary / max(1, len(words)) * 500))
        average_length = sum(len(text.split()) for text in texts) / len(texts)
        depth = min(100, int(average_length * 2))
        questions = sum("?" in text for text in texts)
        relevance = min(100, 60 + questions * 5)
        return {
            "repetition": repetition,
            "relevance": relevance,
            "depth": depth,
            "diversity": diversity,
            "summary": f"{len(rows)} messages; {vocabulary} unique words",
        }
