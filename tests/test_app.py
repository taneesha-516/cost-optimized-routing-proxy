import openai
import pytest
from fastapi.testclient import TestClient

from proxy.app import app, get_client, get_store
from proxy.store import SpendStore
from tests.fakes import FakeClient


@pytest.fixture(autouse=True)
def temp_store(tmp_path):
    """Every test gets its own empty database instead of the real proxy.db."""
    store = SpendStore(str(tmp_path / "test.db"))
    app.dependency_overrides[get_store] = lambda: store
    yield store
    app.dependency_overrides.clear()


@pytest.fixture
def fake():
    """Swap the real OpenAI client for a fake one for the length of a test."""
    client = FakeClient(text="short summary", tokens_in=50, tokens_out=10)
    app.dependency_overrides[get_client] = lambda: client
    yield client


http = TestClient(app)


def test_health():
    assert http.get("/health").json() == {"status": "ok"}


def test_chat_happy_path(fake):
    r = http.post("/chat", json={"task_type": "summarize", "prompt": "Summarize this"})
    assert r.status_code == 200
    body = r.json()
    assert body["text"] == "short summary"
    assert body["model"] == "gpt-6-luna"
    assert body["cost_usd"] > 0


def test_missing_prompt_is_rejected(fake):
    r = http.post("/chat", json={"task_type": "summarize"})
    assert r.status_code == 422
    assert fake.calls == []


def test_over_budget_is_a_400(fake):
    r = http.post(
        "/chat", json={"task_type": "verify", "prompt": "x", "max_output_tokens": 5_000}
    )
    assert r.status_code == 400
    assert "could cost more" in r.json()["detail"]


def test_unknown_tier_is_a_400(fake):
    r = http.post("/chat", json={"task_type": "x", "prompt": "x", "tier": "gigantic"})
    assert r.status_code == 400


def test_openai_failure_is_a_502():
    broken = FakeClient(error=openai.OpenAIError("boom"))
    app.dependency_overrides[get_client] = lambda: broken
    r = http.post("/chat", json={"task_type": "summarize", "prompt": "x"})
    assert r.status_code == 502


def test_stats_counts_chats(fake):
    http.post("/chat", json={"task_type": "summarize", "prompt": "a"})
    http.post("/chat", json={"task_type": "analyze", "prompt": "b"})
    s = http.get("/stats").json()
    assert s["total_requests"] == 2
    assert set(s["by_tier"]) == {"cheap", "balanced"}


def test_missing_api_key_is_a_502(monkeypatch):
    # No fake client here: the real get_client runs and finds no key.
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    get_client.cache_clear()
    r = http.post("/chat", json={"task_type": "summarize", "prompt": "x"})
    assert r.status_code == 502
    assert "OPENAI_API_KEY is not set" in r.json()["detail"]


def test_client_page_is_served():
    r = http.get("/")
    assert r.status_code == 200
    assert "You've optimised" in r.text


def test_admin_page_is_served():
    r = http.get("/admin")
    assert r.status_code == 200
    assert "Try a route" in r.text


@pytest.mark.parametrize("path", ["/static/theme.css", "/static/common.js", "/static/hero.js"])
def test_shared_files_are_served(path):
    # Both pages load these; a missing file would leave them unstyled or broken.
    assert http.get(path).status_code == 200


def test_task_type_defaults_to_auto(fake):
    r = http.post("/chat", json={"prompt": "Summarize this article please"})
    assert r.status_code == 200
    body = r.json()
    assert body["task_type"] == "summarize" and body["auto_detected"] is True
    assert body["tier"] == "cheap"


def test_routes_lists_every_task_type():
    body = http.get("/routes").json()
    assert body["routes"]["summarize"] == "cheap"
    assert body["baseline_tier"] in body["tiers"]
    assert body["tiers"]["cheap"]["price_in"] > 0  # the page uses prices for its preview


def test_recent_endpoint(fake):
    http.post("/chat", json={"task_type": "summarize", "prompt": "a"})
    rows = http.get("/recent").json()
    assert len(rows) == 1 and rows[0]["task_type"] == "summarize"
