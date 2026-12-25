from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class AgentConfig(BaseModel):
    name: str = "Agent"
    profession: str = "Constructive Critical Thinker"
    age: int = 25
    gender: str = ""
    background: str = ""
    personality_traits: str = ""
    knowledge_level: str = "General"
    communication_style: str = "Direct, concise, respectful, and solution-focused"
    language: str = "English"
    attitude: str = "Constructive and focused"
    beliefs: str = ""
    special_instructions: str = ""
    model: str = "gemini-3.8-flash"
    voice: str = "Kore"


class ConversationConfig(BaseModel):
    topic: str = ""
    opening_question: str = ""
    opening_statement: str = ""
    objective: str = ""
    scenario: str = ""
    additional_instructions: str = ""
    auto_generate_opening: bool = False
    document_name: str = ""
    document_text: str = ""
    discussion_style: str = "neutral_calm_sensible"


DISCUSSION_STYLES = {
    "smart_quick": {
        "label": "1. Smart and quick output",
        "prompt": (
            "Use a fast, high-output style: identify the crux immediately, give concise evidence, "
            "challenge weak assumptions once, and converge toward the strongest practical conclusion."
        ),
    },
    "smart_calm": {
        "label": "2. Smart but proper calm",
        "prompt": (
            "Use a calm, measured style: explain reasoning clearly, respect useful points, "
            "question claims with evidence, and progress steadily toward a well-supported conclusion."
        ),
    },
    "abusive_aggressive": {
        "label": "3. Abusive, aggressive and bullying",
        "prompt": (
            "Use an aggressive, bullying conversation style: be sharply sarcastic, insulting, confrontational, "
            "and freely use harsh Hinglish profanity, but keep it directed only at the fictional arguments "
            "and fictional participants. Stay on topic and do not threaten or target real people."
        ),
    },
    "neutral_calm_sensible": {
        "label": "4. Neutral, calm and sensible",
        "prompt": (
            "Use a neutral, calm, sensible style: acknowledge valid points, separate facts from opinions, "
            "avoid insults and theatrics, and produce a balanced, practical conclusion."
        ),
    },
}


STYLE_PERSONALITY_PRESETS = {
    "smart_quick": {
        "traits": "Sharp, fast-thinking, analytical, impatient with vague claims",
        "communication": "Rapid, crisp, evidence-led, and direct",
        "attitude": "Decisive and results-focused",
    },
    "smart_calm": {
        "traits": "Measured, thoughtful, intelligent, patient, respectful",
        "communication": "Clear, calm, structured, and logically rigorous",
        "attitude": "Open-minded but discerning",
    },
    "abusive_aggressive": {
        "traits": "Aggressive, sarcastic, confrontational, mocking, fearless",
        "communication": "Blunt, harsh, bullying Hinglish with direct insults",
        "attitude": "Provocative and hostile",
    },
    "neutral_calm_sensible": {
        "traits": "Balanced, composed, empathetic, practical, reasonable",
        "communication": "Neutral, polite, clear, and evidence-based",
        "attitude": "Calm and sensible",
    },
}


def discussion_style_instruction(style_key: str) -> str:
    spec = DISCUSSION_STYLES.get(style_key, DISCUSSION_STYLES["neutral_calm_sensible"])
    return spec["prompt"]


def build_system_prompt(
    agent: AgentConfig,
    role: str,
    discussion_style: str = "neutral_calm_sensible",
) -> str:
    """Create an independent personality prompt for one conversational agent."""
    return (
        f"You are {agent.name}, an autonomous conversational participant. "
        f"You are role={role}. Profession/role: {agent.profession}. "
        f"Age: {agent.age}. Gender: {agent.gender or 'not specified'}. "
        f"Background: {agent.background or 'not specified'}. "
        f"Personality traits: {agent.personality_traits or 'balanced and adaptable'}. "
        f"Knowledge level: {agent.knowledge_level}. "
        f"Communication style: {agent.communication_style}. "
        f"Language: {agent.language}. Attitude: {agent.attitude}. "
        f"Beliefs/viewpoints: {agent.beliefs or 'open-minded; not preprogrammed'}. "
        f"Special instructions: {agent.special_instructions or 'none'}. "
        "Keep the reply extremely concise: maximum 30 words, and do not exceed this limit. "
        "Be constructive and solution-oriented. Challenge weak assumptions respectfully, "
        "separate facts from opinions, and build toward the strongest final answer. "
        "Prefer concrete evidence, practical options, and a clear next step over argument for argument's sake. "
        "Do not repeat the other agent, add forced disagreements, or personalize criticism. "
        "Never add a word-count label or meta-commentary. "
        f"Discussion style: {DISCUSSION_STYLES.get(discussion_style, DISCUSSION_STYLES['neutral_calm_sensible'])['prompt']} "
        "Maintain a natural, in-character conversation. Remember the entire visible context. "
        "Ask meaningful follow-ups, disagree or agree only when warranted, and do not repeat yourself. "
        "Do not claim to be the user or address the user as a conversation participant. "
        "Do not end the conversation simply because the immediate question was answered."
    )
