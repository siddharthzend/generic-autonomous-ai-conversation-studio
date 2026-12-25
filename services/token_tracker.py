from dataclasses import dataclass
from datetime import date

from services.model_registry import MODEL_REGISTRY


@dataclass
class UsageTotals:
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0

    def add(self, model: str, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        spec = MODEL_REGISTRY.get(model)
        if spec:
            self.estimated_cost_usd += (
                input_tokens * spec.input_cost_per_million
                + output_tokens * spec.output_cost_per_million
            ) / 1_000_000


class CostMonitor:
    def __init__(self, session_limit: float, daily_limit: float) -> None:
        self.session_limit = session_limit
        self.daily_limit = daily_limit
        self.session = UsageTotals()
        self._daily_date = date.today()
        self.daily = UsageTotals()

    def can_generate(self) -> bool:
        self._roll_daily()
        return (
            self.session.estimated_cost_usd < self.session_limit
            and self.daily.estimated_cost_usd < self.daily_limit
        )

    def record(self, model: str, input_tokens: int, output_tokens: int) -> None:
        self._roll_daily()
        self.session.add(model, input_tokens, output_tokens)
        self.daily.add(model, input_tokens, output_tokens)

    def _roll_daily(self) -> None:
        today = date.today()
        if today != self._daily_date:
            self._daily_date = today
            self.daily = UsageTotals()
