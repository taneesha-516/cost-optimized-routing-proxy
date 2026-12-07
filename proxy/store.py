"""Saves every request's cost, and cached answers, in a small SQLite database file.

SQLite comes with Python, needs no server, and keeps the data when the proxy
restarts (the original project kept spend in a list that vanished on restart).
"""

import hashlib
import sqlite3
import time
from datetime import datetime, timezone


class SpendStore:
    def __init__(self, path: str):
        self.path = path
        with self._connect() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS requests (
                    id INTEGER PRIMARY KEY,
                    ts TEXT NOT NULL,          -- UTC time, e.g. 2026-12-07T09:45:00
                    task_type TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    model TEXT NOT NULL,
                    tokens_in INTEGER NOT NULL,
                    tokens_out INTEGER NOT NULL,
                    cost_usd REAL NOT NULL
                )"""
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS cache (
                    key TEXT PRIMARY KEY,      -- fingerprint of model + settings + prompt
                    text TEXT NOT NULL,        -- the saved answer
                    created REAL NOT NULL,     -- seconds since 1970, from time.time()
                    hits INTEGER NOT NULL DEFAULT 0
                )"""
            )
            # Columns added for the savings dashboard. Databases made before that
            # don't have them, so add them if missing (a tiny "migration").
            added = self._add_column(db, "requests", "baseline_cost_usd", "REAL NOT NULL DEFAULT 0")
            if added:
                # Old rows have no baseline. Treat them as "no savings" rather
                # than letting them show a fake negative saving.
                db.execute("UPDATE requests SET baseline_cost_usd = cost_usd")
            self._add_column(db, "requests", "cached", "INTEGER NOT NULL DEFAULT 0")
            self._add_column(db, "requests", "tokens_saved", "INTEGER NOT NULL DEFAULT 0")
            self._add_column(db, "cache", "tokens_in", "INTEGER NOT NULL DEFAULT 0")
            self._add_column(db, "cache", "tokens_out", "INTEGER NOT NULL DEFAULT 0")

    @staticmethod
    def _add_column(db, table: str, column: str, definition: str) -> bool:
        """Add a column if the table doesn't have it yet. Returns True if it was added."""
        existing = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
        if column in existing:
            return False
        db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        return True

    def _connect(self) -> sqlite3.Connection:
        # A fresh connection per operation is simple and safe when the web
        # server handles several requests at once on different threads.
        return sqlite3.connect(self.path)

    def record(
        self,
        task_type,
        tier,
        model,
        tokens_in,
        tokens_out,
        cost_usd,
        baseline_cost_usd=None,
        cached=False,
        tokens_saved=0,
    ) -> None:
        if baseline_cost_usd is None:
            baseline_cost_usd = cost_usd  # no baseline given: count it as "no savings"
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        with self._connect() as db:
            db.execute(
                "INSERT INTO requests (ts, task_type, tier, model, tokens_in, tokens_out,"
                " cost_usd, baseline_cost_usd, cached, tokens_saved)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    ts,
                    task_type,
                    tier,
                    model,
                    tokens_in,
                    tokens_out,
                    cost_usd,
                    baseline_cost_usd,
                    int(cached),
                    tokens_saved,
                ),
            )

    def spent_today(self) -> float:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._connect() as db:
            (total,) = db.execute(
                "SELECT COALESCE(SUM(cost_usd), 0) FROM requests WHERE substr(ts, 1, 10) = ?",
                (today,),
            ).fetchone()
        return total

    # ---- Cache -------------------------------------------------------------

    @staticmethod
    def cache_key(model: str, max_output_tokens: int, prompt: str) -> str:
        """A short fingerprint. Same model + same limit + same prompt = same key."""
        raw = f"{model}\n{max_output_tokens}\n{prompt}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get_cached(self, key: str, max_age_seconds: float) -> dict | None:
        """The saved answer (and the tokens it originally took), or None if missing or too old."""
        with self._connect() as db:
            row = db.execute(
                "SELECT text, created, tokens_in, tokens_out FROM cache WHERE key = ?", (key,)
            ).fetchone()
            if row is None or time.time() - row[1] > max_age_seconds:
                return None
            db.execute("UPDATE cache SET hits = hits + 1 WHERE key = ?", (key,))
        return {"text": row[0], "tokens_in": row[2], "tokens_out": row[3]}

    def save_cached(self, key: str, text: str, tokens_in: int = 0, tokens_out: int = 0) -> None:
        with self._connect() as db:
            # INSERT OR REPLACE: if an old, expired answer exists, overwrite it.
            db.execute(
                "INSERT OR REPLACE INTO cache (key, text, created, hits, tokens_in, tokens_out)"
                " VALUES (?, ?, ?, 0, ?, ?)",
                (key, text, time.time(), tokens_in, tokens_out),
            )

    # ---- Reporting ---------------------------------------------------------

    def stats(self) -> dict:
        """Totals overall, per tier, and savings, for /stats and the dashboard."""
        with self._connect() as db:
            rows = db.execute(
                "SELECT tier, COUNT(*), SUM(tokens_in), SUM(tokens_out), SUM(cost_usd)"
                " FROM requests GROUP BY tier ORDER BY tier"
            ).fetchall()
            totals = db.execute(
                "SELECT COUNT(*), COALESCE(SUM(cached), 0),"
                " COALESCE(SUM(tokens_in + tokens_out), 0), COALESCE(SUM(tokens_saved), 0),"
                " COALESCE(SUM(cost_usd), 0), COALESCE(SUM(baseline_cost_usd), 0)"
                " FROM requests"
            ).fetchone()
        n, cache_hits, tokens_used, tokens_saved, cost, baseline = totals
        saved = baseline - cost
        return {
            "total_requests": n,
            "cache_hits": cache_hits,
            "total_cost_usd": round(cost, 8),
            "spent_today_usd": round(self.spent_today(), 8),
            "baseline_cost_usd": round(baseline, 8),
            "saved_usd": round(saved, 8),
            "saved_percent": round(100 * saved / baseline, 1) if baseline > 0 else 0.0,
            "tokens_used": tokens_used,
            "tokens_saved": tokens_saved,
            "by_tier": {
                tier: {"requests": r, "tokens_in": tin, "tokens_out": tout, "cost_usd": round(c, 8)}
                for tier, r, tin, tout, c in rows
            },
        }

    def recent(self, limit: int = 10) -> list[dict]:
        """The latest requests, newest first, for the dashboard's table."""
        with self._connect() as db:
            db.row_factory = sqlite3.Row  # rows behave like dicts
            rows = db.execute(
                "SELECT ts, task_type, tier, model, tokens_in, tokens_out, cost_usd,"
                " baseline_cost_usd, cached, tokens_saved"
                " FROM requests ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) | {"cached": bool(r["cached"])} for r in rows]
