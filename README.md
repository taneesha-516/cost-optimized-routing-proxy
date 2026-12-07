# Cost-optimised LLM routing proxy

A small web service that sits between your app and a large language model. It sends each
prompt to the **cheapest model that can do the job**, answers repeated prompts **from a cache
for free**, refuses anything that could **break a budget**, and shows **how much it saved**.

**Live demo:** [routing-proxy-2akg.onrender.com](https://routing-proxy-2akg.onrender.com) · [admin dashboard](https://routing-proxy-2akg.onrender.com/admin) · [API docs](https://routing-proxy-2akg.onrender.com/docs)

> Hosted on Render's free plan: the first visit after a quiet spell can take about a minute while the server wakes up.

![Prompt page](docs/screenshots/client.png)

## What it does

| Feature | How it works |
| --- | --- |
| Task routing | `summarize`, `extract`, `classify` go to a small model; `analyze`, `write` to a medium one; `verify` to the large one |
| Auto task detection | With `task_type: "auto"`, keywords in the prompt pick the task (whole words, `verify` checked first) |
| Answer cache | SHA-256 of model + max tokens + prompt, kept 24 hours, checked before anything is spent |
| Budget guards | Refuses a request whose worst case is over $0.05, or that would push today's spend over $5 |
| Savings tracking | Real tokens are priced on the tier used **and** on the largest tier, so the saving is measured, not guessed |
| Two pages | `/` a prompt page for users, `/admin` a dashboard with charts, a live routing diagram and recent requests |

On Groq (the free default), a routed request costs about **49% less** than the large model and a
cache hit costs **nothing**. On OpenAI, where the tiers are further apart, the cheap tier saves about 99%.

![Admin dashboard](docs/screenshots/admin.png)

## How a request flows

```
browser ──> POST /chat ──> detect task + pick tier ──> cache lookup ──hit──> cached answer ($0)
                                                          │ miss
                                                          v
              SQLite <── price + record <── model call <── budget guards ──over──> 400, nothing sent
```

## Tech stack

- **Backend:** Python 3.11+, FastAPI, Pydantic, the OpenAI Python SDK (Responses API), SQLite
- **Providers:** [Groq](https://console.groq.com) (free, default) or OpenAI (paid), both through the same OpenAI-style client
- **Frontend:** plain HTML, CSS and JavaScript with no build step; a canvas animation and hand-drawn SVG charts
- **Tests:** pytest with a fake model client, so no test calls a real API or costs anything (61 tests)

## Run it locally

```bash
python -m venv .venv
.venv\Scripts\activate           # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
copy .env.example .env           # macOS/Linux: cp .env.example .env
```

Open `.env` and paste your key. By default the proxy uses **Groq**, which is free (no credit
card): get a key at https://console.groq.com/keys. To use OpenAI instead (paid), set
`PROVIDER=openai` and `OPENAI_API_KEY`. Never commit `.env`: it is in `.gitignore`.

```bash
pytest                           # 61 tests, free, no key needed
uvicorn proxy.app:app --reload   # then open http://127.0.0.1:8000
```

- **http://127.0.0.1:8000**: type a prompt and see which model answered and what it saved.
- **http://127.0.0.1:8000/admin**: savings ring, cost charts, routing diagram, recent requests.
- **http://127.0.0.1:8000/docs**: interactive API docs.

## API

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/chat` | Route and answer one prompt |
| GET | `/stats` | Requests, cache hits, spend, baseline, saved $ and %, tokens |
| GET | `/recent?limit=N` | Last N requests (1 to 100) |
| GET | `/routes` | Provider, task routes, tiers with prices, budgets |
| GET | `/health` | Liveness check |

```json
POST /chat
{"task_type": "auto", "prompt": "Summarize: the cat sat on the mat."}
```

Send the same prompt again and it comes back with `"cached": true` and costs $0.
Errors: **422** malformed request, **400** refused (over budget or unknown tier), **502** the provider failed.

## Deploy your own (Render, free)

`render.yaml` describes one free web service. In [Render](https://render.com) choose
**New > Blueprint**, pick this repository, and paste your `GROQ_API_KEY` when asked.

- The free plan sleeps after a period without traffic, so the first visit can take about a minute.
- The SQLite file lives on the server's temporary disk, so stats reset when the service restarts.
- A public deployment uses **your** key for every visitor. Groq's free plan doesn't charge, but its
  rate limits are shared by everyone using the site.

## How savings are measured

- **Money saved** compares what you paid with what the *same tokens* would have cost on the
  biggest tier (`BASELINE_TIER` in `config.py`). A larger model might use a different number of
  tokens, so this is an estimate.
- **Tokens saved** come only from the cache. Routing changes *which* model answers, not how many
  tokens it uses, so it saves money but not tokens.
- On Groq, the medium and large tiers are the same model, so `analyze`, `write` and `verify` save 0%.

## Project layout

```
proxy/
  config.py     providers, tiers and prices, routes, keywords, budgets
  router.py     task detection, tier choice, pricing, budget check
  llm.py        the only file that talks to the provider
  service.py    handle(): the steps of one request, in order
  store.py      SQLite spend log, cache and stats (with migrations)
  app.py        FastAPI routes
  static/       client.html, admin.html, theme.css, common.js, hero.js
tests/          one test file per module, using a fake client
try_it.py       send one real request from the command line
render.yaml     Render deployment
```

## Limitations

Keyword detection can guess wrong, the cache only matches identical prompts, SQLite suits a
single server, and there is no login, so anyone who can reach a deployment can use its budget.

Based on the project idea in
[GenAI-Roadmap-with-Notes-and-Projects](https://github.com/AdilShamim8/GenAI-Roadmap-with-Notes-and-Projects/tree/main/projects/08-cost-optimized-routing-proxy).
