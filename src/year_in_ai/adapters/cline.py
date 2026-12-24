"""Cline 适配器：解析 VS Code / Cursor 插件 saoudrizwan.claude-dev 的任务历史与对话。"""

from __future__ import annotations

import json
from pathlib import Path

from ..cache import ScanCache
from ..keywords import analyze_user_text, normalize_project_name
from ..models import AdapterOutput, SessionRecord, TokenStats
from ..pricing import estimate_cost_usd
from .base import BaseAdapter, extract_text_from_content, parse_timestamp, record_activity


class ClineAdapter(BaseAdapter):
    """扫描 Cline 任务汇总（taskHistory.json）与对话文本（api_conversation_history.json）。"""

    agent = "cline"
    label = "Cline"

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        out = AdapterOutput(agent=self.agent, scanned_roots=[str(r) for r in roots])
        for root in roots:
            hist_path = root / "state" / "taskHistory.json"
            if not hist_path.is_file():
                continue
            if cache:
                cached = cache.get(hist_path, year)
                if cached is not None:
                    out.sessions.extend(cached)
                    continue
            try:
                recs = self._parse_history(root, hist_path, year)
            except Exception:
                continue
            if cache:
                cache.put(hist_path, year, recs)
            out.sessions.extend(recs)
        return out

    def _parse_history(self, root: Path, hist_path: Path, year: int) -> list[SessionRecord]:
        items = json.loads(hist_path.read_text(encoding="utf-8", errors="ignore"))
        if not isinstance(items, list):
            return []
        recs: list[SessionRecord] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            tid = str(item.get("id") or "")
            ts = parse_timestamp(item.get("ts"))
            if not tid or not ts:
                continue
            model = str(item.get("modelId") or "cline-unknown")
            proj = normalize_project_name(str(item.get("cwdOnTaskInitialization") or ""))
            in_t = int(item.get("tokensIn") or 0)
            out_t = int(item.get("tokensOut") or 0)
            cr = int(item.get("cacheReads") or 0)
            cw = int(item.get("cacheWrites") or 0)
            raw_cost = float(item.get("totalCost") or 0.0)
            cost = raw_cost if raw_cost > 0 else estimate_cost_usd(model, in_t, out_t, cr, cw)

            rec = SessionRecord(
                agent=self.agent,
                agent_label=self.label,
                session_id=f"cline-{tid}",
                origin="extension",
                project=proj,
                token_coverage="full" if (in_t + out_t + cr + cw) > 0 else "none",
                source_path=str(hist_path),
            )
            if not record_activity(rec, ts, year, count=1):
                continue

            # 读取对应任务的对话文件补全互动轮次与关键词统计
            conv_path = root / "tasks" / tid / "api_conversation_history.json"
            turns = 0
            if conv_path.is_file():
                try:
                    msgs = json.loads(conv_path.read_text(encoding="utf-8", errors="ignore"))
                    if isinstance(msgs, list):
                        for m in msgs:
                            if not isinstance(m, dict):
                                continue
                            role = str(m.get("role") or "").lower()
                            if role == "user":
                                analyze_user_text(extract_text_from_content(m.get("content")), rec.signals)
                            elif role == "assistant":
                                rec.signals.assistant_messages += 1
                                turns += 1
                except Exception:
                    pass
            elif isinstance(item.get("task"), str):
                analyze_user_text(item["task"], rec.signals)

            rec.request_count = max(1, turns)
            if model:
                rec.models[model] = rec.request_count
            if (in_t + out_t + cr + cw) > 0:
                rec.tokens.add(
                    TokenStats(
                        input_tokens=in_t,
                        output_tokens=out_t,
                        cache_read_tokens=cr,
                        cache_write_tokens=cw,
                        cost_usd=cost,
                        has_token_data=True,
                    )
                )
            recs.append(rec)
        return recs
