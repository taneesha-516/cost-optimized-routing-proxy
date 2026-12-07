import pytest

from proxy.service import BudgetExceeded, handle
from tests.fakes import FakeClient


def test_routes_to_the_right_model_and_prices_real_usage():
    fake = FakeClient(tokens_in=1_000, tokens_out=200)
    out = handle("summarize", "Summarize this text", client=fake)

    assert fake.calls[0]["model"] == "gpt-6-luna"
    assert out["tier"] == "cheap"
    assert out["text"] == "hi"
    # 1,000 x $0.10/1M + 200 x $0.50/1M = $0.0002
    assert out["cost_usd"] == pytest.approx(0.0002)


def test_max_output_tokens_is_passed_through():
    fake = FakeClient()
    handle("analyze", "question", max_output_tokens=123, client=fake)
    assert fake.calls[0]["max_output_tokens"] == 123


def test_cut_off_answers_are_flagged():
    out = handle("summarize", "x", client=FakeClient(status="incomplete"))
    assert out["complete"] is False


def test_over_budget_request_never_reaches_openai():
    fake = FakeClient()
    with pytest.raises(BudgetExceeded):
        # Flagship with up to 5,000 output tokens: 5,000 x $40/1M = $0.20 > $0.05
        handle("verify", "check this", max_output_tokens=5_000, client=fake)
    assert fake.calls == []
