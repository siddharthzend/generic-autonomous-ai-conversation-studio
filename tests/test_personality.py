from agents.personality_builder import AgentConfig, build_system_prompt


def test_system_prompt_contains_configured_personality():
    agent = AgentConfig(
        name="Mira",
        profession="Historian",
        age=70,
        personality_traits="patient",
        knowledge_level="Expert",
    )
    prompt = build_system_prompt(agent, "Agent A")
    assert "Mira" in prompt
    assert "Historian" in prompt
    assert "Age: 70" in prompt
    assert "patient" in prompt


def test_discussion_style_is_in_system_prompt():
    agent = AgentConfig(name="A")
    prompt = build_system_prompt(agent, "Agent A", "abusive_aggressive")
    assert "aggressive" in prompt.lower()
    assert "profanity" in prompt.lower()


def test_discussion_styles_generate_distinct_prompts():
    agent = AgentConfig(name="A")
    quick = build_system_prompt(agent, "Agent A", "smart_quick")
    neutral = build_system_prompt(agent, "Agent A", "neutral_calm_sensible")
    aggressive = build_system_prompt(agent, "Agent A", "abusive_aggressive")
    assert "fast" in quick.lower()
    assert "neutral" in neutral.lower()
    assert "bullying" in aggressive.lower()
