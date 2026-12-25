from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class ModelSpec:
    model_id: str
    display_name: str
    input_cost_per_million: float
    output_cost_per_million: float


# Model IDs follow Google AI's current official model naming.
# The app leaves IDs unchanged and never substitutes a missing model.
# USD per million tokens from https://ai.google.dev/gemini-api/docs/pricing.
# 3.8 Flash uses the rate from 1 January 2027 (double the 2026 rate).
MODEL_REGISTRY: Dict[str, ModelSpec] = {
    "gemini-3.1-flash-lite": ModelSpec(
        "gemini-3.1-flash-lite", "Gemini 3.1 Flash-Lite", 0.25, 1.50
    ),
    "gemini-3.8-flash": ModelSpec(
        "gemini-3.8-flash", "Gemini 3.8 Flash", 1.50, 7.50
    ),
}
