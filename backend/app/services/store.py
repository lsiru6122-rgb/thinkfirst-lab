import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4

from app.errors import AppError

TOKEN_LIFETIME = 24 * 60 * 60
CLAIM_LIFETIME = 180


@dataclass(frozen=True)
class Actor:
    id: str
    role: str
    class_id: str


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def token_digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


class Store:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connection(self, write: bool = False) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path, timeout=5)) as connection:
            try:
                connection.row_factory = sqlite3.Row
                connection.execute("PRAGMA foreign_keys=ON")
                if write:
                    connection.execute("BEGIN IMMEDIATE")
                yield connection
                if write:
                    connection.commit()
            finally:
                connection.close()

    def initialize(self):
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with self.connection() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS actors (
                    id TEXT PRIMARY KEY, token_hash TEXT UNIQUE, role TEXT NOT NULL, class_id TEXT NOT NULL,
                    expires REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES actors(id),
                    create_id TEXT NOT NULL, problem_id TEXT NOT NULL, problem_version INTEGER NOT NULL,
                    starter_ast TEXT NOT NULL, started_at TEXT NOT NULL, completed_at TEXT,
                    UNIQUE(owner, create_id)
                );
                CREATE TABLE IF NOT EXISTS attempts (
                    claim_id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id),
                    request_id TEXT NOT NULL, mode TEXT NOT NULL, signature TEXT NOT NULL, code_hash TEXT NOT NULL,
                    started REAL NOT NULL, ast_hash TEXT, finished_at TEXT, summary TEXT,
                    UNIQUE(session_id, request_id)
                );
                CREATE INDEX IF NOT EXISTS attempts_by_session ON attempts(session_id, finished_at);
                CREATE INDEX IF NOT EXISTS sessions_by_owner ON sessions(owner, started_at);
            """)

    def issue_token(self, role: str, class_id: str) -> str:
        token = token_urlsafe(32)
        now = time.time()
        with self.connection(write=True) as connection:
            connection.execute("UPDATE actors SET token_hash=NULL WHERE expires<? AND token_hash IS NOT NULL", (now,))
            connection.execute(
                "INSERT INTO actors VALUES (?, ?, ?, ?, ?)",
                (uuid4().hex, token_digest(token), role, class_id, now + TOKEN_LIFETIME),
            )
        return token

    def authenticate(self, token: str) -> Actor | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT id, role, class_id FROM actors WHERE token_hash=? AND expires>?",
                (token_digest(token), time.time()),
            ).fetchone()
        return Actor(**dict(row)) if row else None

    @staticmethod
    def owner_session(connection, session_id: str, actor: Actor) -> sqlite3.Row:
        row = connection.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
        if not row:
            raise AppError(404, "SESSION_NOT_FOUND", "找不到這個練習階段。")
        if row["owner"] != actor.id:
            raise AppError(403, "FORBIDDEN", "你沒有此練習階段的存取權。")
        return row

    def get_session(self, session_id: str, actor: Actor) -> sqlite3.Row:
        with self.connection() as connection:
            return self.owner_session(connection, session_id, actor)

    def create_session(self, actor: Actor, request_id: str, problem_id: str, version: int, starter_ast: str):
        with self.connection(write=True) as connection:
            existing = connection.execute(
                "SELECT * FROM sessions WHERE owner=? AND create_id=?", (actor.id, request_id)
            ).fetchone()
            if existing:
                if existing["problem_id"] != problem_id:
                    raise AppError(409, "REQUEST_CONFLICT", "這個請求編號已用於另一題。")
                return existing["id"]
            session_id = uuid4().hex
            connection.execute(
                "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?, NULL)",
                (session_id, actor.id, request_id, problem_id, version, starter_ast, utc_now()),
            )
            return session_id

    def claim(self, actor, session_id, request_id, mode, signature, code_hash) -> str | None:
        now = time.time()
        with self.connection(write=True) as connection:
            session = self.owner_session(connection, session_id, actor)
            connection.execute(
                "DELETE FROM attempts WHERE session_id=? AND finished_at IS NULL AND started<?",
                (session_id, now - CLAIM_LIFETIME),
            )
            existing = connection.execute(
                "SELECT * FROM attempts WHERE session_id=? AND request_id=?", (session_id, request_id)
            ).fetchone()
            if existing:
                if existing["signature"] != signature or existing["mode"] != mode:
                    raise AppError(409, "REQUEST_CONFLICT", "這個請求編號已用於其他程式碼或操作。")
                if existing["finished_at"] is None:
                    raise AppError(409, "IN_PROGRESS", "原請求正在處理。")
                return None
            if session["completed_at"]:
                raise AppError(409, "SESSION_COMPLETED", "這次練習已完成，請另開練習。")
            busy = connection.execute(
                "SELECT 1 FROM attempts WHERE session_id=? AND finished_at IS NULL", (session_id,)
            ).fetchone()
            if busy:
                raise AppError(409, "IN_PROGRESS", "這次練習已有執行請求正在處理。")
            claim_id = uuid4().hex
            connection.execute(
                "INSERT INTO attempts (claim_id, session_id, request_id, mode, signature, code_hash, started)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (claim_id, session_id, request_id, mode, signature, code_hash, now),
            )
        return claim_id

    def cancel(self, claim_id: str):
        with self.connection(write=True) as connection:
            connection.execute("DELETE FROM attempts WHERE claim_id=? AND finished_at IS NULL", (claim_id,))

    def finish(self, session, claim_id, ast_hash, summary) -> bool | None:
        when = utc_now()
        with self.connection(write=True) as connection:
            recent = connection.execute(
                "SELECT ast_hash FROM attempts WHERE session_id=? AND finished_at IS NOT NULL"
                " AND ast_hash IS NOT NULL ORDER BY finished_at DESC LIMIT 1", (session["id"],)
            ).fetchone()
            previous = recent["ast_hash"] if recent else session["starter_ast"]
            ast_changed = None if ast_hash is None else ast_hash != previous
            summary["ast_changed"] = ast_changed
            updated = connection.execute(
                "UPDATE attempts SET finished_at=?, ast_hash=?, summary=?"
                " WHERE claim_id=? AND finished_at IS NULL",
                (when, ast_hash, json.dumps(summary), claim_id),
            )
            if updated.rowcount != 1:
                raise AppError(409, "RUN_EXPIRED", "這次請求已逾時，請重新執行。")
            if summary["completed"]:
                connection.execute(
                    "UPDATE sessions SET completed_at=? WHERE id=? AND completed_at IS NULL",
                    (when, session["id"]),
                )
        return ast_changed

    def history(self, actor: Actor, session_id: str | None = None) -> list[dict]:
        with self.connection() as connection:
            if session_id:
                self.owner_session(connection, session_id, actor)
            rows = connection.execute(
                "SELECT sessions.id AS session_id, sessions.problem_id, sessions.completed_at,"
                " attempts.claim_id AS run_id, attempts.mode, attempts.finished_at, attempts.summary"
                " FROM attempts JOIN sessions ON sessions.id=attempts.session_id"
                " WHERE sessions.owner=? AND attempts.finished_at IS NOT NULL"
                " AND (? IS NULL OR sessions.id=?) ORDER BY attempts.finished_at DESC LIMIT 100",
                (actor.id, session_id, session_id),
            ).fetchall()
        return [
            {**{key: row[key] for key in row.keys() if key != "summary"}, **json.loads(row["summary"])}
            for row in rows
        ]

    def completed_problems(self, actor: Actor) -> list[str]:
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT DISTINCT problem_id FROM sessions WHERE owner=? AND completed_at IS NOT NULL", (actor.id,)
            ).fetchall()
        return [row["problem_id"] for row in rows]
