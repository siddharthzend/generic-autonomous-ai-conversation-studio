from services.token_tracker import CostMonitor


def test_session_budget_stops_generation():
    monitor = CostMonitor(session_limit=0.000001, daily_limit=1.0)
    monitor.record("gemini-3.8-flash", 100, 100)
    assert not monitor.can_generate()


def test_usage_totals_are_separate():
    monitor = CostMonitor(session_limit=10.0, daily_limit=10.0)
    monitor.record("gemini-3.1-flash-lite", 1000, 500)
    assert monitor.session.input_tokens == 1000
    assert monitor.session.output_tokens == 500
