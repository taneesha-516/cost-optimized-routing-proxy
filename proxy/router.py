"""Pure logic: which tier to use, and how much a request costs.

Nothing here talks to the network, which makes it easy to test.
"""

import re

from proxy.config import (
    BASELINE_TIER,
    DEFAULT_TIER,
    GENERAL_TASK,
    MAX_COST_PER_REQUEST,
    ROUTES,
    TASK_KEYWORDS,
    TIERS,
)


def guess_task_type(prompt: str) -> str:
    """Pick a task type from keywords in the prompt (used when task_type is "auto").

    Whole words only, so "showcase" doesn't match "how" and "rewrite" isn't
    needed to match "write". Returns GENERAL_TASK if nothing matches.
    """
    text = prompt.lower()
    for task, words in TASK_KEYWORDS.items():
        for word in words:
            if re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text):
                return task
    return GENERAL_TASK


def pick_tier(task_type: str, override: str | None = None) -> str:
    """Return the tier for a task type. An explicit, valid override wins."""
    if override is not None:
        if override not in TIERS:
            raise ValueError(f"Unknown tier: {override!r}")
        return override
    return ROUTES.get(task_type, DEFAULT_TIER)


def cost_usd(tier: str, tokens_in: int, tokens_out: int) -> float:
    """Dollar cost of a request, given token counts and the tier's prices."""
    prices = TIERS[tier]
    return (tokens_in * prices["price_in"] + tokens_out * prices["price_out"]) / 1_000_000


def estimate_tokens(text: str) -> int:
    """Rough token count before calling the model: about 4 characters per token.

    Only used for the budget check *before* a call. After the call we use the
    real counts the provider sends back.
    """
    return max(1, len(text) // 4)


def within_budget(tier: str, tokens_in: int, max_tokens_out: int) -> bool:
    """True if the worst case (the model uses every output token) fits the budget."""
    return cost_usd(tier, tokens_in, max_tokens_out) <= MAX_COST_PER_REQUEST


def baseline_cost_usd(tokens_in: int, tokens_out: int) -> float:
    """What the same tokens would cost on the baseline (biggest) tier.

    This is an estimate: a different model would not produce exactly the same
    number of tokens, but it's the fairest simple comparison.
    """
    return cost_usd(BASELINE_TIER, tokens_in, tokens_out)
