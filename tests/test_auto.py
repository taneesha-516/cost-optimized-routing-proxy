import pytest

from proxy.config import GENERAL_TASK
from proxy.router import guess_task_type, pick_tier
from proxy.service import handle
from tests.fakes import FakeClient


@pytest.mark.parametrize(
    "prompt, expected",
    [
        ("Summarize this article in two lines", "summarize"),
        ("tl;dr of the meeting notes", "summarize"),
        ("Extract the dates as JSON", "extract"),
        ("Classify the sentiment of this review", "classify"),
        ("Write a short email to my teacher", "write"),
        ("Explain how vaccines work", "analyze"),
        ("Compare Python and Java", "analyze"),
        ("Is this true: the moon is made of cheese?", "verify"),
        # verify is checked first, so a "summary" that needs checking goes to verify
        ("Check this summary, is it correct?", "verify"),
    ],
)
def test_guesses_task_from_keywords(prompt, expected):
    assert guess_task_type(prompt) == expected


def test_whole_words_only():
    # "showcase" contains "how" and "whyever" contains "why", but neither is a keyword match
    assert guess_task_type("A showcase of whyever") == GENERAL_TASK


def test_no_match_goes_to_default_tier():
    assert guess_task_type("hello there") == GENERAL_TASK
    assert pick_tier(GENERAL_TASK) == "balanced"


def test_handle_auto_reports_what_it_detected():
    out = handle("auto", "Summarize: the cat sat on the mat", client=FakeClient())
    assert out["task_type"] == "summarize"
    assert out["auto_detected"] is True
    assert out["tier"] == "cheap"


def test_explicit_task_type_is_not_auto():
    out = handle("verify", "Summarize this", client=FakeClient())
    assert out["task_type"] == "verify" and out["auto_detected"] is False
