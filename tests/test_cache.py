import pytest

from proxy.service import handle
from proxy.store import SpendStore
from tests.fakes import FakeClient


@pytest.fixture
def store(tmp_path):
    return SpendStore(str(tmp_path / "test.db"))


def test_second_identical_request_is_free(store):
    fake = FakeClient(text="answer")
    first = handle("summarize", "same question", client=fake, store=store)
    second = handle("summarize", "same question", client=fake, store=store)

    assert len(fake.calls) == 1  # OpenAI was only asked once
    assert first["cached"] is False and second["cached"] is True
    assert second["text"] == "answer" and second["cost_usd"] == 0
    assert store.stats()["cache_hits"] == 1


def test_different_prompt_or_tier_is_not_shared(store):
    fake = FakeClient()
    handle("summarize", "question A", client=fake, store=store)
    handle("summarize", "question B", client=fake, store=store)
    handle("analyze", "question A", client=fake, store=store)  # different model
    assert len(fake.calls) == 3


def test_use_cache_false_always_calls(store):
    fake = FakeClient()
    handle("summarize", "q", client=fake, store=store, use_cache=False)
    handle("summarize", "q", client=fake, store=store, use_cache=False)
    assert len(fake.calls) == 2


def test_cut_off_answers_are_not_cached(store):
    fake = FakeClient(status="incomplete")
    handle("summarize", "q", client=fake, store=store)
    handle("summarize", "q", client=fake, store=store)
    assert len(fake.calls) == 2


def test_expired_answers_are_not_used(store, monkeypatch):
    fake = FakeClient()
    handle("summarize", "q", client=fake, store=store)
    monkeypatch.setattr("proxy.service.CACHE_TTL_SECONDS", -1)  # everything is "too old"
    handle("summarize", "q", client=fake, store=store)
    assert len(fake.calls) == 2


def test_cache_hit_works_even_when_daily_budget_is_used_up(store, monkeypatch):
    fake = FakeClient()
    handle("summarize", "q", client=fake, store=store)
    monkeypatch.setattr("proxy.service.DAILY_BUDGET_USD", 0.0)
    assert handle("summarize", "q", client=fake, store=store)["cached"] is True
