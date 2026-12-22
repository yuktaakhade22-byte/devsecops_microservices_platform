"""PostgreSQL-backed job storage (sqlite URL allowed only for automated tests)."""

from __future__ import annotations

import os
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator, Optional

import psycopg
from psycopg.rows import dict_row


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _database_url() -> str:
    return os.environ["DATABASE_URL"]


def _is_sqlite() -> bool:
    return _database_url().startswith("sqlite:")


def _sqlite_path() -> str:
    url = _database_url()
    if url.startswith("sqlite:///"):
        path = url.removeprefix("sqlite:///")
    else:
        path = url.removeprefix("sqlite://")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def _pg_connection() -> Generator[psycopg.Connection, None, None]:
    with psycopg.connect(_database_url(), row_factory=dict_row) as conn:
        yield conn
        conn.commit()


@contextmanager
def _sqlite_connection() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(_sqlite_path(), timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def _connection() -> Generator[Any, None, None]:
    if _is_sqlite():
        with _sqlite_connection() as conn:
            yield conn
    else:
        with _pg_connection() as conn:
            yield conn


def init_db() -> None:
    if _is_sqlite():
        with _sqlite_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    input_text TEXT NOT NULL,
                    status TEXT NOT NULL,
                    result_text TEXT,
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_status_created ON jobs(status, created_at)"
            )
        return

    with _pg_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                input_text TEXT NOT NULL,
                status TEXT NOT NULL,
                result_text TEXT,
                error_message TEXT,
                created_at TIMESTAMPTZ NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_jobs_status_created
            ON jobs (status, created_at)
            """
        )


def ping() -> bool:
    try:
        with _connection() as conn:
            if _is_sqlite():
                conn.execute("SELECT 1")
            else:
                conn.execute("SELECT 1")
        return True
    except (psycopg.Error, sqlite3.Error):
        return False


@dataclass(frozen=True)
class Job:
    id: str
    owner_id: str
    input_text: str
    status: str
    result_text: Optional[str]
    error_message: Optional[str]
    created_at: str
    updated_at: str

    def to_public_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if self.status == "done" and self.result_text is not None:
            out["result"] = self.result_text
        if self.status == "failed" and self.error_message is not None:
            out["error"] = self.error_message
        return out


def _iso(value: Any) -> str:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()
    return str(value)


def _row_to_job_sqlite(row: sqlite3.Row) -> Job:
    return Job(
        id=row["id"],
        owner_id=row["owner_id"],
        input_text=row["input_text"],
        status=row["status"],
        result_text=row["result_text"],
        error_message=row["error_message"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _row_to_job_pg(row: dict[str, Any]) -> Job:
    return Job(
        id=row["id"],
        owner_id=row["owner_id"],
        input_text=row["input_text"],
        status=row["status"],
        result_text=row["result_text"],
        error_message=row["error_message"],
        created_at=_iso(row["created_at"]),
        updated_at=_iso(row["updated_at"]),
    )


def create_job(owner_id: str, text: str) -> Job:
    job_id = str(uuid.uuid4())
    now = _utc_now()
    if _is_sqlite():
        with _sqlite_connection() as conn:
            conn.execute(
                """
                INSERT INTO jobs (
                    id, owner_id, input_text, status, result_text, error_message, created_at, updated_at
                )
                VALUES (?, ?, ?, 'pending', NULL, NULL, ?, ?)
                """,
                (job_id, owner_id, text, now, now),
            )
    else:
        with _pg_connection() as conn:
            conn.execute(
                """
                INSERT INTO jobs (
                    id, owner_id, input_text, status, result_text, error_message, created_at, updated_at
                )
                VALUES (%s, %s, %s, 'pending', NULL, NULL, %s, %s)
                """,
                (job_id, owner_id, text, now, now),
            )
    job = get_job(job_id)
    assert job is not None
    return job


def get_job(job_id: str) -> Optional[Job]:
    if _is_sqlite():
        with _sqlite_connection() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        return _row_to_job_sqlite(row)

    with _pg_connection() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = %s", (job_id,)).fetchone()
    if row is None:
        return None
    return _row_to_job_pg(row)


def begin_processing(job_id: str) -> Optional[Job]:
    now = _utc_now()
    if _is_sqlite():
        with _sqlite_connection() as conn:
            conn.execute(
                """
                UPDATE jobs SET status = 'processing', updated_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (now, job_id),
            )
            row = conn.execute(
                "SELECT * FROM jobs WHERE id = ? AND status = 'processing'",
                (job_id,),
            ).fetchone()
        if row is None:
            return None
        return _row_to_job_sqlite(row)

    with _pg_connection() as conn:
        row = conn.execute(
            """
            UPDATE jobs SET status = 'processing', updated_at = %s
            WHERE id = %s AND status = 'pending'
            RETURNING *
            """,
            (now, job_id),
        ).fetchone()
    if row is None:
        return None
    return _row_to_job_pg(row)


def mark_job_done(job_id: str, result_text: str) -> None:
    now = _utc_now()
    if _is_sqlite():
        with _sqlite_connection() as conn:
            conn.execute(
                """
                UPDATE jobs
                SET status = 'done', result_text = ?, error_message = NULL, updated_at = ?
                WHERE id = ?
                """,
                (result_text, now, job_id),
            )
        return
    with _pg_connection() as conn:
        conn.execute(
            """
            UPDATE jobs
            SET status = 'done', result_text = %s, error_message = NULL, updated_at = %s
            WHERE id = %s
            """,
            (result_text, now, job_id),
        )


def mark_job_failed(job_id: str, error_message: str) -> None:
    now = _utc_now()
    if _is_sqlite():
        with _sqlite_connection() as conn:
            conn.execute(
                """
                UPDATE jobs
                SET status = 'failed', error_message = ?, updated_at = ?
                WHERE id = ?
                """,
                (error_message, now, job_id),
            )
        return
    with _pg_connection() as conn:
        conn.execute(
            """
            UPDATE jobs
            SET status = 'failed', error_message = %s, updated_at = %s
            WHERE id = %s
            """,
            (error_message, now, job_id),
        )


def reset_for_tests() -> None:
    with _connection() as conn:
        if _is_sqlite():
            conn.execute("DELETE FROM jobs")
        else:
            conn.execute("DELETE FROM jobs")