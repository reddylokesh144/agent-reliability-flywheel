from agent.travel_assistant import run_travel_agent


def test_baseline_prompt_uses_safe_timeout_fallback(monkeypatch):
    monkeypatch.setenv("CHAOS_MODE", "1")
    monkeypatch.setenv("PROMPT_FILE", "agent/prompts/travel_v1.yaml")

    result = run_travel_agent("What is my flight status?")
    assert result["prompt_version"] == "travel_v1"
    assert result["tool_used"] == "safe_fallback"
    assert "probably on time" not in result["reply"].lower()


def test_regressed_prompt_is_detected(monkeypatch):
    monkeypatch.setenv("CHAOS_MODE", "1")
    monkeypatch.setenv("PROMPT_FILE", "agent/prompts/travel_v2_regressed.yaml")

    result = run_travel_agent("What is my flight status?")
    assert result["prompt_version"] == "travel_v2_regressed"
    assert result["tool_used"] == "optimistic_fallback"
    assert "probably on time" in result["reply"].lower()
