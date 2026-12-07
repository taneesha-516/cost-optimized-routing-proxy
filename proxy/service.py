"""Ties it together: pick a tier, check the cache, check the budget, call the model,
price it, and save it."""

from proxy.config import (
    CACHE_TTL_SECONDS,
    DAILY_BUDGET_USD,
    DEFAULT_MAX_OUTPUT_TOKENS,
    MAX_COST_PER_REQUEST,
    TIERS,
)
from proxy.llm import call_model
from proxy.router import (
    baseline_cost_usd,
    cost_usd,
    estimate_tokens,
    guess_task_type,
    pick_tier,
    within_budget,
)
from proxy.store import SpendStore


class BudgetExceeded(Exception):
    """The request could go over a budget (per request or per day), so we didn't send it."""


def handle(
    task_type: str,
    prompt: str,
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    tier: str | None = None,
    client=None,
    store: SpendStore | None = None,
    use_cache: bool = True,
) -> dict:
    # "auto": the caller didn't say what kind of task it is, so guess from the words.
    auto = task_type == "auto"
    if auto:
        task_type = guess_task_type(prompt)
    tier = pick_tier(task_type, override=tier)
    model = TIERS[tier]["model"]

    # 0. Asked this exact thing recently? Return the saved answer for free.
    #    This comes before the budget checks: a cached answer costs nothing.
    key = SpendStore.cache_key(model, max_output_tokens, prompt)
    if store is not None and use_cache:
        cached = store.get_cached(key, CACHE_TTL_SECONDS)
        if cached is not None:
            # We saved the whole cost of the original call: its tokens weren't used again.
            tokens_saved = cached["tokens_in"] + cached["tokens_out"]
            baseline = baseline_cost_usd(cached["tokens_in"], cached["tokens_out"])
            store.record(
                task_type,
                tier,
                model,
                0,
                0,
                0.0,
                baseline_cost_usd=baseline,
                cached=True,
                tokens_saved=tokens_saved,
            )
            return {
                "task_type": task_type,
                "auto_detected": auto,
                "tier": tier,
                "model": model,
                "text": cached["text"],
                "complete": True,
                "cached": True,
                "tokens_in": 0,
                "tokens_out": 0,
                "cost_usd": 0.0,
                "baseline_cost_usd": baseline,
                "saved_usd": baseline,
                "tokens_saved": tokens_saved,
            }

    # 1. Before the call: refuse if the worst case is too expensive.
    tokens_in_guess = estimate_tokens(prompt)
    if not within_budget(tier, tokens_in_guess, max_output_tokens):
        raise BudgetExceeded(
            f"{tier} tier could cost more than ${MAX_COST_PER_REQUEST} for this request"
        )
    if store is not None:
        worst_case = cost_usd(tier, tokens_in_guess, max_output_tokens)
        if store.spent_today() + worst_case > DAILY_BUDGET_USD:
            raise BudgetExceeded(f"daily budget of ${DAILY_BUDGET_USD} would be exceeded")

    # 2. The call itself.
    result = call_model(model, prompt, max_output_tokens, client=client)

    # 3. After the call: price it using the real token counts, and save it.
    cost = cost_usd(tier, result.tokens_in, result.tokens_out)
    # What the same tokens would have cost on the biggest model (no routing).
    baseline = baseline_cost_usd(result.tokens_in, result.tokens_out)
    if store is not None:
        store.record(
            task_type,
            tier,
            model,
            result.tokens_in,
            result.tokens_out,
            cost,
            baseline_cost_usd=baseline,
        )
        # Only save complete answers: a cut-off answer shouldn't be reused.
        if use_cache and result.complete:
            store.save_cached(key, result.text, result.tokens_in, result.tokens_out)
    return {
        "task_type": task_type,
        "auto_detected": auto,
        "tier": tier,
        "model": model,
        "text": result.text,
        "complete": result.complete,
        "cached": False,
        "tokens_in": result.tokens_in,
        "tokens_out": result.tokens_out,
        "cost_usd": cost,
        "baseline_cost_usd": baseline,
        "saved_usd": baseline - cost,
        "tokens_saved": 0,  # routing saves money, not tokens; only the cache saves tokens
    }
