import asyncio
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import text

from config import settings
from db.connection import PostgresDatabase, get_sqlite_path
from models import (
    ClarifyingQuestion,
    ScopeDiffItem,
    ScopeDiffResult,
    ScopeItem,
    ScopeRecord,
)


class ScopeRepository:
    """Persistence layer supporting SQLite (stdlib) locally and Postgres in Docker."""

    def __init__(self, sqlite_path: Path | None = None) -> None:
        self.use_postgres = settings.database.url.startswith("postgresql")
        self.sqlite_path = sqlite_path or get_sqlite_path()
        self.pg = PostgresDatabase(settings.database.url) if self.use_postgres else None

    async def init(self) -> None:
        if self.use_postgres and self.pg is not None:
            await self.pg.init_tables()
            return
        await asyncio.to_thread(self._init_sqlite_sync)

    def _init_sqlite_sync(self) -> None:
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.sqlite_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS scopes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    meeting_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    transcript TEXT NOT NULL,
                    scope_items TEXT NOT NULL,
                    clarifying_questions TEXT NOT NULL DEFAULT '[]',
                    assumptions TEXT NOT NULL,
                    out_of_scope TEXT NOT NULL DEFAULT '[]',
                    proposal_markdown TEXT NOT NULL DEFAULT '',
                    total_hours_low INTEGER NOT NULL,
                    total_hours_high INTEGER NOT NULL,
                    total_price_low REAL NOT NULL,
                    total_price_high REAL NOT NULL,
                    is_approved INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS scope_diffs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    previous_scope_id INTEGER NOT NULL,
                    current_scope_id INTEGER NOT NULL,
                    changed_items TEXT NOT NULL,
                    new_items TEXT NOT NULL,
                    removed_items TEXT NOT NULL,
                    out_of_scope_items TEXT NOT NULL,
                    extra_quote REAL NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS model_calls (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task TEXT NOT NULL,
                    model_id TEXT NOT NULL,
                    prompt_version TEXT NOT NULL,
                    prompt_tokens INTEGER,
                    completion_tokens INTEGER,
                    cost_inr REAL,
                    latency_ms INTEGER,
                    created_at TEXT NOT NULL
                )
            """)
            conn.commit()

    async def create_scope(
        self,
        meeting_id: str,
        version: int,
        transcript: str,
        scope_items: list[ScopeItem],
        clarifying_questions: list[ClarifyingQuestion],
        assumptions: list[str],
        out_of_scope: list[str],
        proposal_markdown: str,
        total_hours_low: int,
        total_hours_high: int,
        total_price_low: float,
        total_price_high: float,
    ) -> ScopeRecord:
        created_at = datetime.now(timezone.utc).isoformat()
        items_json = json.dumps([i.model_dump() for i in scope_items])
        q_json = json.dumps([q.model_dump() for q in clarifying_questions])
        assump_json = json.dumps(assumptions)
        oos_json = json.dumps(out_of_scope)

        if self.use_postgres and self.pg is not None:
            async with self.pg.session_maker() as session:
                res = await session.execute(
                    text("""
                        INSERT INTO scopes (
                            meeting_id, version, transcript, scope_items, clarifying_questions,
                            assumptions, out_of_scope, proposal_markdown,
                            total_hours_low, total_hours_high, total_price_low, total_price_high,
                            is_approved, created_at
                        ) VALUES (
                            :meeting_id, :version, :transcript, CAST(:scope_items AS jsonb),
                            CAST(:clarifying_questions AS jsonb), CAST(:assumptions AS jsonb),
                            CAST(:out_of_scope AS jsonb), :proposal_markdown,
                            :total_hours_low, :total_hours_high, :total_price_low, :total_price_high,
                            false, :created_at
                        ) RETURNING id
                    """),
                    {
                        "meeting_id": meeting_id,
                        "version": version,
                        "transcript": transcript,
                        "scope_items": items_json,
                        "clarifying_questions": q_json,
                        "assumptions": assump_json,
                        "out_of_scope": oos_json,
                        "proposal_markdown": proposal_markdown,
                        "total_hours_low": total_hours_low,
                        "total_hours_high": total_hours_high,
                        "total_price_low": total_price_low,
                        "total_price_high": total_price_high,
                        "created_at": created_at,
                    },
                )
                new_id = int(res.scalar_one())
                await session.commit()
        else:
            def _insert() -> int:
                with sqlite3.connect(self.sqlite_path) as conn:
                    cur = conn.execute(
                        """
                        INSERT INTO scopes (
                            meeting_id, version, transcript, scope_items, clarifying_questions,
                            assumptions, out_of_scope, proposal_markdown,
                            total_hours_low, total_hours_high, total_price_low, total_price_high,
                            is_approved, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                        """,
                        (
                            meeting_id,
                            version,
                            transcript,
                            items_json,
                            q_json,
                            assump_json,
                            oos_json,
                            proposal_markdown,
                            total_hours_low,
                            total_hours_high,
                            total_price_low,
                            total_price_high,
                            created_at,
                        ),
                    )
                    conn.commit()
                    return int(cur.lastrowid or 0)

            new_id = await asyncio.to_thread(_insert)

        return ScopeRecord(
            id=new_id,
            meeting_id=meeting_id,
            version=version,
            transcript=transcript,
            scope_items=scope_items,
            clarifying_questions=clarifying_questions,
            assumptions=assumptions,
            out_of_scope=out_of_scope,
            proposal_markdown=proposal_markdown,
            total_hours_low=total_hours_low,
            total_hours_high=total_hours_high,
            total_price_low=total_price_low,
            total_price_high=total_price_high,
            is_approved=False,
            created_at=created_at,
        )

    async def get_scope(self, scope_id: int) -> ScopeRecord | None:
        if self.use_postgres and self.pg is not None:
            async with self.pg.session_maker() as session:
                res = await session.execute(
                    text("SELECT * FROM scopes WHERE id = :id"), {"id": scope_id}
                )
                row = res.mappings().first()
                return self._row_to_scope(dict(row)) if row else None

        def _get() -> dict[str, Any] | None:
            with sqlite3.connect(self.sqlite_path) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute("SELECT * FROM scopes WHERE id = ?", (scope_id,)).fetchone()
                return dict(row) if row else None

        row = await asyncio.to_thread(_get)
        return self._row_to_scope(row) if row else None

    async def get_latest_scope_for_meeting(self, meeting_id: str) -> ScopeRecord | None:
        if self.use_postgres and self.pg is not None:
            async with self.pg.session_maker() as session:
                res = await session.execute(
                    text("SELECT * FROM scopes WHERE meeting_id = :mid ORDER BY version DESC LIMIT 1"),
                    {"mid": meeting_id},
                )
                row = res.mappings().first()
                return self._row_to_scope(dict(row)) if row else None

        def _get() -> dict[str, Any] | None:
            with sqlite3.connect(self.sqlite_path) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT * FROM scopes WHERE meeting_id = ? ORDER BY version DESC LIMIT 1",
                    (meeting_id,),
                ).fetchone()
                return dict(row) if row else None

        row = await asyncio.to_thread(_get)
        return self._row_to_scope(row) if row else None

    async def list_scopes(self) -> list[ScopeRecord]:
        if self.use_postgres and self.pg is not None:
            async with self.pg.session_maker() as session:
                res = await session.execute(text("SELECT * FROM scopes ORDER BY id DESC"))
                return [self._row_to_scope(dict(r)) for r in res.mappings().all()]

        def _list() -> list[dict[str, Any]]:
            with sqlite3.connect(self.sqlite_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("SELECT * FROM scopes ORDER BY id DESC").fetchall()
                return [dict(r) for r in rows]

        rows = await asyncio.to_thread(_list)
        return [self._row_to_scope(r) for r in rows]

    async def approve_scope(self, scope_id: int) -> ScopeRecord | None:
        if self.use_postgres and self.pg is not None:
            async with self.pg.session_maker() as session:
                await session.execute(
                    text("UPDATE scopes SET is_approved = true WHERE id = :id"),
                    {"id": scope_id},
                )
                await session.commit()
        else:
            def _approve() -> None:
                with sqlite3.connect(self.sqlite_path) as conn:
                    conn.execute("UPDATE scopes SET is_approved = 1 WHERE id = ?", (scope_id,))
                    conn.commit()

            await asyncio.to_thread(_approve)
        return await self.get_scope(scope_id)

    async def save_diff(self, diff: ScopeDiffResult) -> None:
        changed = json.dumps([d.model_dump() for d in diff.changed_items])
        new = json.dumps([d.model_dump() for d in diff.new_items])
        removed = json.dumps([d.model_dump() for d in diff.removed_items])
        oos = json.dumps([d.model_dump() for d in diff.out_of_scope_items])

        if self.use_postgres and self.pg is not None:
            async with self.pg.session_maker() as session:
                await session.execute(
                    text("""
                        INSERT INTO scope_diffs (
                            previous_scope_id, current_scope_id, changed_items,
                            new_items, removed_items, out_of_scope_items, extra_quote
                        ) VALUES (
                            :prev, :curr, CAST(:changed AS jsonb), CAST(:new AS jsonb),
                            CAST(:removed AS jsonb), CAST(:oos AS jsonb), :extra
                        )
                    """),
                    {
                        "prev": diff.previous_scope_id,
                        "curr": diff.current_scope_id,
                        "changed": changed,
                        "new": new,
                        "removed": removed,
                        "oos": oos,
                        "extra": diff.extra_quote,
                    },
                )
                await session.commit()
            return

        def _save() -> None:
            with sqlite3.connect(self.sqlite_path) as conn:
                conn.execute(
                    """
                    INSERT INTO scope_diffs (
                        previous_scope_id, current_scope_id, changed_items,
                        new_items, removed_items, out_of_scope_items, extra_quote
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        diff.previous_scope_id,
                        diff.current_scope_id,
                        changed,
                        new,
                        removed,
                        oos,
                        diff.extra_quote,
                    ),
                )
                conn.commit()

        await asyncio.to_thread(_save)

    async def get_diff_for_scope(self, current_scope_id: int) -> ScopeDiffResult | None:
        def _parse_list(val: Any) -> list[ScopeDiffItem]:
            raw = json.loads(val) if isinstance(val, str) else (val or [])
            return [ScopeDiffItem(**item) for item in raw]

        if self.use_postgres and self.pg is not None:
            async with self.pg.session_maker() as session:
                res = await session.execute(
                    text("SELECT * FROM scope_diffs WHERE current_scope_id = :cid ORDER BY id DESC LIMIT 1"),
                    {"cid": current_scope_id},
                )
                row = res.mappings().first()
                if not row:
                    return None
                return ScopeDiffResult(
                    previous_scope_id=int(row["previous_scope_id"]),
                    current_scope_id=int(row["current_scope_id"]),
                    changed_items=_parse_list(row["changed_items"]),
                    new_items=_parse_list(row["new_items"]),
                    removed_items=_parse_list(row["removed_items"]),
                    out_of_scope_items=_parse_list(row["out_of_scope_items"]),
                    extra_quote=float(row["extra_quote"] or 0.0),
                )

        def _get() -> dict[str, Any] | None:
            with sqlite3.connect(self.sqlite_path) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT * FROM scope_diffs WHERE current_scope_id = ? ORDER BY id DESC LIMIT 1",
                    (current_scope_id,),
                ).fetchone()
                return dict(row) if row else None

        row = await asyncio.to_thread(_get)
        if not row:
            return None
        return ScopeDiffResult(
            previous_scope_id=int(row["previous_scope_id"]),
            current_scope_id=int(row["current_scope_id"]),
            changed_items=_parse_list(row["changed_items"]),
            new_items=_parse_list(row["new_items"]),
            removed_items=_parse_list(row["removed_items"]),
            out_of_scope_items=_parse_list(row["out_of_scope_items"]),
            extra_quote=float(row["extra_quote"] or 0.0),
        )

    async def log_model_call(
        self,
        task: str,
        model_id: str,
        prompt_version: str,
        prompt_tokens: int,
        completion_tokens: int,
        cost_inr: float,
        latency_ms: int,
    ) -> None:
        created_at = datetime.now(timezone.utc).isoformat()
        if self.use_postgres and self.pg is not None:
            try:
                async with self.pg.session_maker() as session:
                    await session.execute(
                        text("""
                            INSERT INTO model_calls (
                                task, model_id, prompt_version, prompt_tokens,
                                completion_tokens, cost_inr, latency_ms, created_at
                            ) VALUES (:task, :model, :pv, :pt, :ct, :cost, :lat, :ca)
                        """),
                        {
                            "task": task,
                            "model": model_id,
                            "pv": prompt_version,
                            "pt": prompt_tokens,
                            "ct": completion_tokens,
                            "cost": cost_inr,
                            "lat": latency_ms,
                            "ca": created_at,
                        },
                    )
                    await session.commit()
            except Exception:
                pass
            return

        def _log() -> None:
            with sqlite3.connect(self.sqlite_path) as conn:
                conn.execute(
                    """
                    INSERT INTO model_calls (
                        task, model_id, prompt_version, prompt_tokens,
                        completion_tokens, cost_inr, latency_ms, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        task,
                        model_id,
                        prompt_version,
                        prompt_tokens,
                        completion_tokens,
                        cost_inr,
                        latency_ms,
                        created_at,
                    ),
                )
                conn.commit()

        try:
            await asyncio.to_thread(_log)
        except Exception:
            pass

    @staticmethod
    def _row_to_scope(row: dict[str, Any]) -> ScopeRecord:
        def _decode(val: Any) -> Any:
            if isinstance(val, str):
                return json.loads(val)
            return val

        raw_items = _decode(row["scope_items"]) or []
        raw_q = _decode(row.get("clarifying_questions", "[]")) or []
        raw_assump = _decode(row["assumptions"]) or []
        raw_oos = _decode(row.get("out_of_scope", "[]")) or []

        return ScopeRecord(
            id=int(row["id"]),
            meeting_id=str(row["meeting_id"]),
            version=int(row["version"]),
            transcript=str(row["transcript"]),
            scope_items=[ScopeItem(**i) for i in raw_items],
            clarifying_questions=[ClarifyingQuestion(**q) for q in raw_q],
            assumptions=[str(a) for a in raw_assump],
            out_of_scope=[str(o) for o in raw_oos],
            proposal_markdown=str(row.get("proposal_markdown", "")),
            total_hours_low=int(row["total_hours_low"]),
            total_hours_high=int(row["total_hours_high"]),
            total_price_low=float(row["total_price_low"]),
            total_price_high=float(row["total_price_high"]),
            is_approved=bool(row["is_approved"]),
            created_at=str(row["created_at"]),
        )


scope_repo = ScopeRepository()
