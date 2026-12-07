"""All the settings in one place, so you never hunt for a magic number.

Prices are US dollars per 1 million tokens, checked December 2026. Prices change:
check them now and then and update them here.
"""

import os

from dotenv import load_dotenv

load_dotenv()  # copy the settings in .env into environment variables

# Which company's models to use. Set PROVIDER in .env: "groq" (free) or "openai" (paid).
PROVIDER = os.getenv("PROVIDER", "groq")

# Both speak the same OpenAI-style API, so only the address, the key and the
# model names differ. Each tier is a "size" of model: cheaper is faster but weaker.
PROVIDERS = {
    "groq": {
        # Free plan: no credit card, but limited to roughly 30 requests a minute and
        # 1,000 a day per model. https://console.groq.com/docs/rate-limits
        # The prices are Groq's paid prices, so /stats shows what the same traffic
        # *would* cost. On the free plan you pay nothing.
        # Groq's free lineup has no bigger model than gpt-oss-120b, so balanced and
        # flagship share it. https://console.groq.com/docs/models
        "base_url": "https://api.groq.com/openai/v1",
        "api_key_env": "GROQ_API_KEY",
        "tiers": {
            "cheap": {"model": "openai/gpt-oss-20b", "price_in": 0.17, "price_out": 0.36},
            "balanced": {"model": "openai/gpt-oss-120b", "price_in": 0.33, "price_out": 0.71},
            "flagship": {"model": "openai/gpt-oss-120b", "price_in": 0.33, "price_out": 0.71},
        },
    },
    "openai": {
        # Paid only, minimum $5 prepaid. https://developers.openai.com/api/docs/pricing
        "base_url": None,  # None means the OpenAI SDK's normal address
        "api_key_env": "OPENAI_API_KEY",
        "tiers": {
            "cheap": {"model": "gpt-6-luna", "price_in": 0.10, "price_out": 0.50},
            "balanced": {"model": "gpt-6.1-terra", "price_in": 1.00, "price_out": 5.00},
            "flagship": {"model": "gpt-6.2-astra", "price_in": 8.00, "price_out": 40.00},
        },
    },
}

if PROVIDER not in PROVIDERS:
    raise ValueError(f"PROVIDER must be one of {list(PROVIDERS)}, not {PROVIDER!r}")

TIERS = PROVIDERS[PROVIDER]["tiers"]

# The caller says what kind of job it is, and we look up the tier.
ROUTES = {
    "summarize": "cheap",
    "extract": "cheap",
    "classify": "cheap",
    "analyze": "balanced",
    "write": "balanced",
    "verify": "flagship",
}

# For task_type "auto": guess the task from words in the prompt. Checked in this
# order, and the first task with a matching word wins. Order matters: "check if
# this summary is correct" should be verify, not summarize, so verify comes first.
# This is a simple keyword rule, not AI: it's free, instant and predictable.
TASK_KEYWORDS = {
    "verify": ["verify", "fact-check", "fact check", "is it correct", "is this correct",
               "is it true", "is this true", "check this", "double-check", "double check"],
    "summarize": ["summarize", "summarise", "summary", "tl;dr", "tldr", "shorten", "in short"],
    "extract": ["extract", "pull out", "as json", "list all", "find all"],
    "classify": ["classify", "categorize", "categorise", "sentiment", "label this", "is this spam"],
    "write": ["write", "draft", "compose", "rewrite", "email", "poem", "story", "caption"],
    "analyze": ["analyze", "analyse", "compare", "explain", "why", "pros and cons",
                "trade-off", "tradeoff", "evaluate", "difference between"],
}

# What "auto" falls back to when no keyword matches. It isn't in ROUTES, so it
# goes to DEFAULT_TIER below.
GENERAL_TASK = "general"

# Used when the caller sends a task type we don't know.
DEFAULT_TIER = "balanced"

# The most one request is allowed to cost, in dollars.
MAX_COST_PER_REQUEST = 0.05

# The longest answer we allow when the caller doesn't say. This also caps cost.
DEFAULT_MAX_OUTPUT_TOKENS = 1000

# The most all requests together may cost in one day (UTC), in dollars.
DAILY_BUDGET_USD = 5.00

# Where spend is saved. A plain file, created automatically on first use.
DB_PATH = "proxy.db"

# How long a saved answer can be reused for an identical request, in seconds.
CACHE_TTL_SECONDS = 24 * 60 * 60

# Savings are measured against this tier: "what if every request had gone to the
# biggest model, with no routing and no cache?"
BASELINE_TIER = "flagship"
