import pytest
from openai import OpenAIError

from proxy.config import PROVIDERS
from proxy.llm import make_client


@pytest.mark.parametrize("provider", list(PROVIDERS))
def test_every_provider_has_all_three_tiers(provider):
    assert set(PROVIDERS[provider]["tiers"]) == {"cheap", "balanced", "flagship"}


def test_groq_client_points_at_groq(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    client = make_client("groq")
    assert "api.groq.com" in str(client.base_url)


def test_missing_key_gives_a_clear_error(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(OpenAIError, match="GROQ_API_KEY is not set"):
        make_client("groq")
