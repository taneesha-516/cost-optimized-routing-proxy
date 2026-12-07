import sqlite3

import pytest

from proxy.router import baseline_cost_usd, cost_usd
from proxy.service import handle
from proxy.store import SpendStore
from tests.fakes import FakeClient


@pytest.fixture
def store(tmp_path):
    return SpendStore(str(tmp_path / "test.db"))


def test_baseline_is_the_flagship_price():
    assert baseline_cost_usd(1000, 200) == cost_usd("flagship", 1000, 200)


def test_routed_request_reports_its_saving(store):
    out = handle("summarize", "q", client=FakeClient(tokens_in=1000, tokens_out=200), store=store)
    # cheap: 1000 x $0.10 + 200 x $0.50 = $0.0002 ; flagship: 1000 x $8 + 200 x $40 = $0.016
    assert out["cost_usd"] == pytest.approx(0.0002)
    assert out["baseline_cost_usd"] == pytest.approx(0.016)
    assert out["saved_usd"] == pytest.approx(0.0158)
    assert out["tokens_saved"] == 0  # routing saves money, not tokens


def test_cache_hit_saves_all_tokens_and_the_whole_baseline(store):
    fake = FakeClient(tokens_in=1000, tokens_out=200)
    handle("summarize", "q", client=fake, store=store)
    hit = handle("summarize", "q", client=fake, store=store)
    assert hit["cached"] is True
    assert hit["tokens_saved"] == 1200
    assert hit["cost_usd"] == 0
    assert hit["saved_usd"] == pytest.approx(0.016)


def test_stats_totals(store):
    fake = FakeClient(tokens_in=1000, tokens_out=200)
    handle("summarize", "q", client=fake, store=store)  # fresh: costs $0.0002
    handle("summarize", "q", client=fake, store=store)  # cache hit: costs $0
    s = store.stats()
    assert s["total_requests"] == 2
    assert s["cache_hits"] == 1
    assert s["tokens_used"] == 1200
    assert s["tokens_saved"] == 1200
    assert s["total_cost_usd"] == pytest.approx(0.0002)
    assert s["baseline_cost_usd"] == pytest.approx(0.032)
    assert s["saved_usd"] == pytest.approx(0.0318)
    assert s["saved_percent"] == pytest.approx(99.4)


def test_recent_is_newest_first(store):
    handle("summarize", "first", client=FakeClient(), store=store)
    handle("analyze", "second", client=FakeClient(), store=store)
    rows = store.recent()
    assert [r["task_type"] for r in rows] == ["analyze", "summarize"]
    assert rows[0]["cached"] is False


def test_old_database_is_upgraded_without_losing_data(tmp_path):
    """A proxy.db made before the dashboard existed must keep working."""
    path = str(tmp_path / "old.db")
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE requests (id INTEGER PRIMARY KEY, ts TEXT NOT NULL, task_type TEXT NOT NULL,"
        " tier TEXT NOT NULL, model TEXT NOT NULL, tokens_in INTEGER NOT NULL,"
        " tokens_out INTEGER NOT NULL, cost_usd REAL NOT NULL)"
    )
    db.execute(
        "CREATE TABLE cache (key TEXT PRIMARY KEY, text TEXT NOT NULL, created REAL NOT NULL,"
        " hits INTEGER NOT NULL DEFAULT 0)"
    )
    db.execute(
        "INSERT INTO requests (ts, task_type, tier, model, tokens_in, tokens_out, cost_usd)"
        " VALUES ('2026-12-07T10:00:00', 'summarize', 'cheap', 'm', 86, 58, 0.0000355)"
    )
    db.commit()
    db.close()

    s = SpendStore(path).stats()
    assert s["total_requests"] == 1
    assert s["total_cost_usd"] == pytest.approx(0.0000355)
    assert s["saved_usd"] == 0  # old rows count as "no savings", never negative
