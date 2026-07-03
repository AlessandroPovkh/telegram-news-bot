from __future__ import annotations

import sqlite3
from datetime import date, datetime, time, timezone, tzinfo
from pathlib import Path
from typing import Optional, Union

from telegram_news_bot.models import DraftPost


class Storage:
    def __init__(self, path: Union[str, Path]):
        self.path = Path(path)

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS seen_items (
                    fingerprint TEXT PRIMARY KEY,
                    url TEXT NOT NULL,
                    seen_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS published_items (
                    fingerprint TEXT PRIMARY KEY,
                    url TEXT NOT NULL,
                    published_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS rejected_items (
                    fingerprint TEXT PRIMARY KEY,
                    url TEXT NOT NULL,
                    rejected_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS drafts (
                    fingerprint TEXT PRIMARY KEY,
                    caption TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    image_url TEXT,
                    as_text INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS failures (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fingerprint TEXT,
                    url TEXT,
                    error TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def mark_seen(self, fingerprint: str, url: str) -> None:
        self._execute(
            "INSERT OR IGNORE INTO seen_items (fingerprint, url, seen_at) VALUES (?, ?, ?)",
            (fingerprint, url, _iso_now()),
        )

    def has_seen(self, fingerprint: str) -> bool:
        return self._exists("seen_items", fingerprint)

    def record_published(self, fingerprint: str, url: str, published_at: datetime) -> None:
        self._execute(
            """
            INSERT OR REPLACE INTO published_items (fingerprint, url, published_at)
            VALUES (?, ?, ?)
            """,
            (fingerprint, url, _iso(published_at)),
        )

    def has_published(self, fingerprint: str) -> bool:
        return self._exists("published_items", fingerprint)

    def latest_published_at(self) -> Optional[datetime]:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                SELECT published_at
                FROM published_items
                ORDER BY published_at DESC
                LIMIT 1
                """
            )
            row = cursor.fetchone()
        if row is None:
            return None
        published_at = datetime.fromisoformat(row[0])
        if published_at.tzinfo is None:
            return published_at.replace(tzinfo=timezone.utc)
        return published_at.astimezone(timezone.utc)

    def count_published_on(self, day: date, day_timezone: tzinfo = timezone.utc) -> int:
        start = (
            datetime.combine(day, time.min)
            .replace(tzinfo=day_timezone)
            .astimezone(timezone.utc)
            .isoformat()
        )
        end = (
            datetime.combine(day, time.max)
            .replace(tzinfo=day_timezone)
            .astimezone(timezone.utc)
            .isoformat()
        )
        with self._connect() as connection:
            cursor = connection.execute(
                """
                SELECT COUNT(*)
                FROM published_items
                WHERE published_at >= ? AND published_at <= ?
                """,
                (start, end),
            )
            return int(cursor.fetchone()[0])

    def record_rejected(self, fingerprint: str, url: str) -> None:
        self._execute(
            "INSERT OR REPLACE INTO rejected_items (fingerprint, url, rejected_at) VALUES (?, ?, ?)",
            (fingerprint, url, _iso_now()),
        )

    def has_rejected(self, fingerprint: str) -> bool:
        return self._exists("rejected_items", fingerprint)

    def record_failure(self, error: str, fingerprint: Optional[str] = None, url: Optional[str] = None) -> None:
        self._execute(
            "INSERT INTO failures (fingerprint, url, error, created_at) VALUES (?, ?, ?, ?)",
            (fingerprint, url, error, _iso_now()),
        )

    def save_draft(self, fingerprint: str, draft: DraftPost) -> None:
        self._execute(
            """
            INSERT OR REPLACE INTO drafts (fingerprint, caption, source_url, image_url, as_text, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                fingerprint,
                draft.caption,
                draft.source_url,
                draft.image_url,
                1 if draft.as_text else 0,
                _iso_now(),
            ),
        )

    def get_draft(self, fingerprint: str) -> Optional[DraftPost]:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                SELECT caption, source_url, image_url, as_text
                FROM drafts
                WHERE fingerprint = ?
                LIMIT 1
                """,
                (fingerprint,),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        return DraftPost(caption=row[0], source_url=row[1], image_url=row[2], as_text=bool(row[3]))

    def delete_draft(self, fingerprint: str) -> None:
        self._execute("DELETE FROM drafts WHERE fingerprint = ?", (fingerprint,))

    def _exists(self, table: str, fingerprint: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "SELECT 1 FROM {} WHERE fingerprint = ? LIMIT 1".format(table),
                (fingerprint,),
            )
            return cursor.fetchone() is not None

    def _execute(self, sql: str, params: tuple) -> None:
        with self._connect() as connection:
            connection.execute(sql, params)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.path))


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()
