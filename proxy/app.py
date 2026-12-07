"""The HTTP layer. Turns web requests into calls to service.handle().

Run it with:  uvicorn proxy.app:app --reload
Then open http://127.0.0.1:8000 for the client page, /admin for the admin
dashboard, or /docs for the raw API.
"""

from functools import lru_cache
from pathlib import Path

import openai
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from proxy.config import (
    BASELINE_TIER,
    DAILY_BUDGET_USD,
    DB_PATH,
    DEFAULT_MAX_OUTPUT_TOKENS,
    DEFAULT_TIER,
    PROVIDER,
    ROUTES,
    TIERS,
)
from proxy.llm import make_client
from proxy.service import BudgetExceeded, handle
from proxy.store import SpendStore

app = FastAPI(title="Routing proxy")

STATIC = Path(__file__).parent / "static"

# Shared CSS and JavaScript for both pages, served at /static/...
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(openai.OpenAIError)
def provider_error(request: Request, exc: openai.OpenAIError) -> JSONResponse:
    """The provider failed (missing or bad key, rate limit, outage). Not the caller's fault."""
    return JSONResponse(status_code=502, content={"detail": f"Upstream model error: {exc}"})


class ChatRequest(BaseModel):
    """What the caller sends. Pydantic rejects bad input with a clear 422 error."""

    task_type: str = Field(
        default="auto", min_length=1, examples=["summarize"],
        description='What kind of task this is. "auto" guesses it from the prompt.',
    )
    prompt: str = Field(min_length=1, examples=["Summarize: the cat sat on the mat."])
    max_output_tokens: int = Field(default=DEFAULT_MAX_OUTPUT_TOKENS, ge=16, le=32_000)
    tier: str | None = Field(default=None, description="Optional: force cheap, balanced or flagship")
    use_cache: bool = Field(default=True, description="Set false to always get a fresh answer")


@lru_cache
def get_client() -> openai.OpenAI:
    """One shared client, created the first time it's needed.

    Tests replace this with a fake client, so they never call OpenAI.
    """
    return make_client()


@lru_cache
def get_store() -> SpendStore:
    """One shared spend database. Tests replace this with a temporary one."""
    return SpendStore(DB_PATH)


@app.get("/", include_in_schema=False)
def client_page() -> FileResponse:
    """The client page: a prompt box and how much you've optimised."""
    return FileResponse(STATIC / "client.html")


@app.get("/admin", include_in_schema=False)
def admin_page() -> FileResponse:
    """The admin dashboard: totals, charts, routing diagram and recent requests."""
    return FileResponse(STATIC / "admin.html")


@app.get("/routes")
def routes() -> dict:
    """Which task type goes to which tier, and each tier's model and prices."""
    return {
        "provider": PROVIDER,
        "routes": ROUTES,
        "tiers": TIERS,  # model name and prices, so the page can preview costs
        "baseline_tier": BASELINE_TIER,
        "default_tier": DEFAULT_TIER,
        "daily_budget_usd": DAILY_BUDGET_USD,
        "default_max_output_tokens": DEFAULT_MAX_OUTPUT_TOKENS,
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/chat")
def chat(req: ChatRequest, client=Depends(get_client), store=Depends(get_store)) -> dict:
    try:
        return handle(
            req.task_type,
            req.prompt,
            req.max_output_tokens,
            req.tier,
            client=client,
            store=store,
            use_cache=req.use_cache,
        )
    except (BudgetExceeded, ValueError) as e:
        # The caller's request is the problem (too expensive, or an unknown tier).
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/stats")
def stats(store=Depends(get_store)) -> dict:
    """Requests, money spent, money and tokens saved, overall and per tier."""
    return store.stats()


@app.get("/recent")
def recent(limit: int = 10, store=Depends(get_store)) -> list[dict]:
    """The latest requests, newest first."""
    return store.recent(min(max(limit, 1), 100))
