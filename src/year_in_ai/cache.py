"""SQLite 文件级增量缓存：按路径、年份、mtime 与大小跳过未变动文件。"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from .models import SessionRecord

PARSER_VERSION = "v3"


class ScanCache:
    """轻量只读扫描增量缓存。"""

    def __init__(self, db_path: Path | None) -> None:
        self.db_path = db_path
        self._conn: sqlite3.Connection | None = None
        if db_path is not None:
            db_path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(db_path))
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS file_cache (
                    file_key TEXT NOT NULL,
                    year INTEGER NOT NULL,
                    parser_version TEXT NOT NULL,
                    mtime_ns INTEGER NOT NULL,
                    file_size INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY (file_key, year, parser_version)
                )
                """
            )
            self._conn.commit()

    def _key(self, path: Path) -> str:
        return os.path.normcase(str(path))

    def get(self, path: Path, year: int) -> list[SessionRecord] | None:
        """命中缓存返回 SessionRecord 列表，未命中返回 None。"""
        if self._conn is None:
            return None
        try:
            st = path.stat()
        except OSError:
            return None
        row = self._conn.execute(
            """
            SELECT mtime_ns, file_size, payload_json
            FROM file_cache
            WHERE file_key = ? AND year = ? AND parser_version = ?
            """,
            (self._key(path), year, PARSER_VERSION),
        ).fetchone()
        if not row:
            return None
        if row[0] != st.st_mtime_ns or row[1] != st.st_size:
            return None
        try:
            items = json.loads(row[2])
            return [SessionRecord.from_snapshot_dict(it) for it in items]
        except Exception:
            return None

    def put(self, path: Path, year: int, sessions: list[SessionRecord]) -> None:
        """写入单文件的解析缓存。"""
        if self._conn is None:
            return
        try:
            st = path.stat()
        except OSError:
            return
        payload = json.dumps([s.to_snapshot_dict() for s in sessions], ensure_ascii=False)
        self._conn.execute(
            """
            INSERT OR REPLACE INTO file_cache
            (file_key, year, parser_version, mtime_ns, file_size, payload_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (self._key(path), year, PARSER_VERSION, st.st_mtime_ns, st.st_size, payload),
        )

    def commit(self) -> None:
        if self._conn is not None:
            self._conn.commit()

    def close(self) -> None:
        if self._conn is not None:
            self._conn.commit()
            self._conn.close()
            self._conn = None
