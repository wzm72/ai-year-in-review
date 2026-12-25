"""通用 JSONL 适配器（Kimi / Grok / MiniMax / ZCode / TRAE）与 One 协作统计适配器。"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from ..cache import ScanCache
from ..keywords import analyze_user_text, normalize_project_name
from ..models import AdapterOutput, ExtraMetric, SessionRecord, TokenStats
from ..pricing import estimate_cost_usd
from .base import (
    BaseAdapter,
    extract_text_from_content,
    iter_jsonl,
    open_sqlite_readonly,
    parse_timestamp,
    record_activity,
    walk_files,
)


class GenericJsonlAdapter(BaseAdapter):
    """通用 JSONL 会话日志扫描器，覆盖 Kimi / Grok / MiniMax / ZCode / TRAE。"""

    def __init__(self, agent: str, label: str) -> None:
        self.agent = agent
        self.label = label

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        out = AdapterOutput(agent=self.agent, scanned_roots=[str(r) for r in roots])
        for root in roots:
            for fp in walk_files(root):
                if fp.suffix.lower() != ".jsonl":
                    continue
                if cache:
                    cached = cache.get(fp, year)
                    if cached is not None:
                        out.sessions.extend(cached)
                        continue
                try:
                    rec = self._parse_generic(fp, year)
                except Exception:
                    continue
                recs = [rec] if rec is not None else []
                if cache:
                    cache.put(fp, year, recs)
                out.sessions.extend(recs)
        return out

    def _parse_generic(self, fp: Path, year: int) -> SessionRecord | None:
        rec = SessionRecord(
            agent=self.agent,
            agent_label=self.label,
            session_id=f"{self.agent}-{fp.stem}",
            origin="cli",
            token_coverage="none",
            source_path=str(fp),
        )
        fallback_ts = fp.stat().st_mtime
        has_hit = False

        for obj in iter_jsonl(fp):
            ts = parse_timestamp(obj.get("timestamp") or obj.get("created_at") or obj.get("time")) or fallback_ts
            cwd = obj.get("cwd") or obj.get("project_path")
            if isinstance(cwd, str) and cwd and not rec.project:
                rec.project = normalize_project_name(cwd)

            role = str(obj.get("role") or "").lower()
            msg = obj.get("message") if isinstance(obj.get("message"), dict) else {}
            if not role and isinstance(msg.get("role"), str):
                role = msg["role"].lower()

            if role == "user":
                if record_activity(rec, ts, year, count=0):
                    has_hit = True
                    txt = extract_text_from_content(obj.get("content") or msg.get("content"))
                    analyze_user_text(txt, rec.signals)

            usage = obj.get("usage") or msg.get("usage")
            if isinstance(usage, dict):
                in_t = int(usage.get("input_tokens") or usage.get("prompt_tokens") or usage.get("input") or 0)
                out_t = int(usage.get("output_tokens") or usage.get("completion_tokens") or usage.get("output") or 0)
                cr = int(usage.get("cache_read_input_tokens") or usage.get("cache_read_tokens") or usage.get("cached_input_tokens") or 0)
                cw = int(usage.get("cache_creation_input_tokens") or usage.get("cache_write_tokens") or 0)
                if in_t + out_t + cr + cw > 0 and record_activity(rec, ts, year, count=1):
                    has_hit = True
                    rec.token_coverage = "full"
                    rec.request_count += 1
                    rec.signals.assistant_messages += 1
                    model = str(obj.get("model") or msg.get("model") or f"{self.agent}-unknown")
                    rec.models[model] = rec.models.get(model, 0) + 1
                    rec.tokens.add(
                        TokenStats(
                            input_tokens=in_t,
                            output_tokens=out_t,
                            cache_read_tokens=cr,
                            cache_write_tokens=cw,
                            cost_usd=estimate_cost_usd(model, in_t, out_t, cr, cw),
                            has_token_data=True,
                        )
                    )
            elif role == "assistant":
                if record_activity(rec, ts, year, count=1):
                    has_hit = True
                    rec.request_count += 1
                    rec.signals.assistant_messages += 1

        if not has_hit or (rec.request_count == 0 and rec.signals.user_messages == 0):
            return None
        return rec


class OneCollabAdapter(BaseAdapter):
    """可选读取 One 工作台自身协作记录（one.db 任务/交接、reviews、orchestration）。"""

    agent = "one_collab"
    label = "agent工作台"

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        out = AdapterOutput(agent=self.agent, scanned_roots=[str(r) for r in roots])
        y_start = f"{year}-01-01"
        y_end = f"{year + 1}-01-01"

        for root in roots:
            db_path = root / "one.db"
            if db_path.is_file():
                try:
                    with open_sqlite_readonly(db_path) as conn:
                        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                        if "tasks" in tables:
                            cnt = int(
                                conn.execute(
                                    "SELECT COUNT(*) FROM tasks WHERE created_at >= ? AND created_at < ?",
                                    (y_start, y_end),
                                ).fetchone()[0]
                                or 0
                            )
                            if cnt > 0:
                                out.extras.append(ExtraMetric("one", "tasks", "agent工作台创建任务", cnt))
                        if "task_handoffs" in tables:
                            cnt = int(
                                conn.execute(
                                    "SELECT COUNT(*) FROM task_handoffs WHERE created_at >= ? AND created_at < ?",
                                    (y_start, y_end),
                                ).fetchone()[0]
                                or 0
                            )
                            if cnt > 0:
                                out.extras.append(ExtraMetric("one", "handoffs", "One 会话交接次数", cnt))
                except Exception:
                    pass

            rl = root / "reviews" / "review_links.json"
            if rl.is_file():
                try:
                    data = json.loads(rl.read_text(encoding="utf-8", errors="ignore"))
                    links = data.get("links") if isinstance(data, dict) else []
                    hlinks = data.get("handoff_links") if isinstance(data, dict) else []
                    if isinstance(links, list) and links:
                        out.extras.append(ExtraMetric("one", "reviews", "One 独立交叉审查", len(links)))
                    if isinstance(hlinks, list) and hlinks:
                        out.extras.append(ExtraMetric("one", "handoff_links", "One 交接文档链", len(hlinks)))
                except Exception:
                    pass
        return out
