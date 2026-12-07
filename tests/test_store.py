import pytest

from proxy.service import BudgetExceeded, handle
from proxy.store import SpendStore
from tests.fakes import FakeClient


@pytest.fixture
def store(tmp_path):
    return SpendStore(str(tmp_path / "test.db"))  # a fresh database file per test


def test_empty_store(store):
    assert store.spent_today() == 0
    assert store.stats()["total_requests"] == 0


def test_record_and_stats(store):
    store.record("summarize", "cheap", "m1", 100, 10, 0.001)
    store.record("summarize", "cheap", "m1", 100, 10, 0.001)
    store.record("analyze", "balanced", "m2", 100, 10, 0.01)
    s = store.stats()
    assert s["total_requests"] == 3
    assert s["by_tier"]["cheap"]["requests"] == 2
    assert s["total_cost_usd"] == pytest.approx(0.012)
    assert store.spent_today() == pytest.approx(0.012)


def test_data_survives_a_restart(tmp_path):
    path = str(tmp_path / "keep.db")
    SpendStore(path).record("summarize", "cheap", "m1", 1, 1, 0.5)
    assert SpendStore(path).spent_today() == pytest.approx(0.5)  # new object, same file


def test_handle_records_each_call(store):
    handle("summarize", "hello", client=FakeClient(tokens_in=1000, tokens_out=200), store=store)
    assert store.stats()["by_tier"]["cheap"]["cost_usd"] == pytest.approx(0.0002)


def test_daily_budget_blocks_before_calling_openai(store, monkeypatch):
    monkeypatch.setattr("proxy.service.DAILY_BUDGET_USD", 1.00)
    store.record("verify", "flagship", "m3", 0, 0, 1.00)  # whole budget already spent
    fake = FakeClient()
    with pytest.raises(BudgetExceeded, match="daily"):
        handle("summarize", "hello", client=fake, store=store)
    assert fake.calls == []
