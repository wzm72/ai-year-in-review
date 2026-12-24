"""适配器公共基类与只读 I/O 工具（JSONL / Zstd / 只读防锁 SQLite / 时间解析）。"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from ..cache import ScanCache
from ..models import AdapterOutput, SessionRecord

# 遍历时跳过的重型缓存与依赖目录（保留 .sessions / .system_generated 等隐藏业务目录）
SKIP_WALK_DIRS = {
    "node_modules", "Cache", "Code Cache", "GPUCache", "DawnGraphiteCache",
    "DawnWebGPUCache", "CachedData", "CachedExtensions", "CachedExtensionVSIXs",
    "blob_storage", "Crashpad", "IndexedDB", "Local Storage", "Network",
    "Service Worker", "Session Storage", "Partitions", "Shared Dictionary",
    "VideoDecodeStats", "ShaderCache", "GrShaderCache", "__pycache__", ".git",
}


def parse_timestamp(val: Any) -> float | None:
    """将 ISO8601 字符串或秒/毫秒/微秒时间戳统一转为 Unix 秒时间戳。"""
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        v = float(val)
        if v <= 0:
            return None
        if v > 1e14:
            return v / 1_000_000.0
        if v > 1e11:
            return v / 1_000.0
        return v
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        if s.isdigit():
            return parse_timestamp(int(s))
        try:
            if s.endswith("Z"):
                s = s[:-1] + "+00:00"
            return datetime.fromisoformat(s).timestamp()
        except ValueError:
            return None
    return None


def local_day_and_hour(ts: float) -> tuple[int, str, int]:
    """将 Unix 秒时间戳转换为本地时区的 (year, YYYY-MM-DD, hour)。"""
    dt = datetime.fromtimestamp(ts)
    return dt.year, dt.strftime("%Y-%m-%d"), dt.hour


def record_activity(session: SessionRecord, ts: float, year: int, count: int = 1) -> bool:
    """若时间戳落在目标年份内，则累计活跃日与小时分布并返回 True。"""
    y, day, hour = local_day_and_hour(ts)
    if y != year:
        return False
    session.day_requests[day] = session.day_requests.get(day, 0) + count
    session.hour_requests[hour] = session.hour_requests.get(hour, 0) + count
    if session.first_ts == 0.0 or ts < session.first_ts:
        session.first_ts = ts
    if ts > session.last_ts:
        session.last_ts = ts
    return True


def extract_text_from_content(content: Any) -> str:
    """从字符串或 OpenAI/Anthropic 多模态内容块数组中提取纯文本。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                t = item.get("text") or item.get("input_text") or item.get("content")
                if isinstance(t, str):
                    parts.append(t)
            if sum(len(p) for p in parts) >= 600:
                break
        return "\n".join(parts)
    if isinstance(content, dict):
        t = content.get("text") or content.get("content")
        return t if isinstance(t, str) else ""
    return ""


def iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """流式读取 .jsonl 或 .jsonl.zst 文件，自动跳过坏行。"""
    if path.suffix.lower() == ".zst":
        zstd_mod = None
        try:
            import zstandard as zstd  # type: ignore
            zstd_mod = zstd
        except ImportError:
            zstd_mod = None
        if zstd_mod is None:
            raise RuntimeError("MISSING_ZSTANDARD")
        with path.open("rb") as fh:
            dctx = zstd_mod.ZstdDecompressor()
            with dctx.stream_reader(fh) as reader:
                text_stream = io.TextIOWrapper(reader, encoding="utf-8", errors="ignore")
                for line in text_stream:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(obj, dict):
                        yield obj
        return

    with path.open("r", encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                yield obj


def walk_files(root: Path) -> Iterator[Path]:
    """安全遍历目录（包含隐藏业务子目录，跳过浏览器/依赖缓存，吞掉权限异常）。"""
    def _on_error(_err: OSError) -> None:
        return

    for dirpath, dirnames, filenames in os.walk(root, onerror=_on_error):
        dirnames[:] = [d for d in dirnames if d not in SKIP_WALK_DIRS]
        base = Path(dirpath)
        for fn in filenames:
            yield base / fn


@contextlib.contextmanager
def open_sqlite_readonly(db_path: Path) -> Iterator[sqlite3.Connection]:
    """只读打开 SQLite 数据库；若遇到主程序持锁则自动拷贝到临时目录只读打开。"""
    uri = f"file:{db_path.as_posix()}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=1.5)
        conn.execute("PRAGMA query_only = ON;")
        # 触发一次轻量校验确保可读且未锁死
        conn.execute("SELECT 1 FROM sqlite_master LIMIT 1;").fetchone()
        try:
            yield conn
        finally:
            conn.close()
        return
    except sqlite3.OperationalError:
        pass

    with tempfile.TemporaryDirectory(prefix="year_in_ai_db_") as tmp_dir:
        tmp_db = Path(tmp_dir) / db_path.name
        shutil.copy2(db_path, tmp_db)
        for suffix in ("-wal", "-shm"):
            side = Path(str(db_path) + suffix)
            if side.exists():
                try:
                    shutil.copy2(side, Path(str(tmp_db) + suffix))
                except OSError:
                    pass
        conn = sqlite3.connect(f"file:{tmp_db.as_posix()}?mode=ro", uri=True)
        try:
            yield conn
        finally:
            conn.close()


class BaseAdapter:
    """所有 AI 数据源适配器的统一基类。"""

    agent: str = "unknown"
    label: str = "Unknown"

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        raise NotImplementedError
