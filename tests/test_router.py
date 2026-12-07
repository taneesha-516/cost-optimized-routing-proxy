import pytest

from proxy.router import cost_usd, estimate_tokens, pick_tier, within_budget


def test_known_task_types_go_to_their_tier():
    assert pick_tier("summarize") == "cheap"
    assert pick_tier("analyze") == "balanced"
    assert pick_tier("verify") == "flagship"


def test_unknown_task_type_uses_default():
    assert pick_tier("something-new") == "balanced"


def test_override_wins():
    assert pick_tier("summarize", override="flagship") == "flagship"


def test_bad_override_is_rejected():
    with pytest.raises(ValueError):
        pick_tier("summarize", override="gigantic")


def test_cost_math():
    # 1M input tokens at $0.10 plus 1M output tokens at $0.50 = $0.60
    assert cost_usd("cheap", 1_000_000, 1_000_000) == pytest.approx(0.60)
    assert cost_usd("cheap", 0, 0) == 0


def test_estimate_tokens():
    assert estimate_tokens("a" * 400) == 100
    assert estimate_tokens("") == 1  # never zero


def test_budget_guard():
    assert within_budget("cheap", 1_000, 500)            # tiny request: fine
    assert not within_budget("flagship", 10_000, 1_000)  # $0.15: too expensive
