"""豆包（Doubao CLI / Agent）适配器：解析 doubao_cli 下的 trajectory.jsonl。"""

from __future__ import annotations

from pathlib import Path

from ..cache import ScanCache
from ..keywords import analyze_user_text
from ..models import AdapterOutput, ScanNotice, SessionRecord
from .base import BaseAdapter, extract_text_from_content, iter_jsonl, record_activity, walk_files


class DoubaoAdapter(BaseAdapter):
    """扫描豆包 CLI / Agent 本地轨迹文件（trajectory.jsonl），不含云端聊天桌面端。"""

    agent = "doubao"
    label = "豆包 (Doubao)"

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        out = AdapterOutput(agent=self.agent, scanned_roots=[str(r) for r in roots])
        for root in roots:
            for fp in walk_files(root):
                if fp.name != "trajectory.jsonl":
                    continue
                if cache:
                    cached = cache.get(fp, year)
                    if cached is not None:
                        out.sessions.extend(cached)
                        continue
                try:
                    rec = self._parse_trajectory(fp, year)
                except PermissionError:
                    out.notices.append(ScanNotice(self.agent, "warning", f"无权限读取：{fp}"))
                    continue
                except Exception:
                    continue
                recs = [rec] if rec is not None else []
                if cache:
                    cache.put(fp, year, recs)
                out.sessions.extend(recs)

        if out.sessions:
            out.notices.append(
                ScanNotice(
                    self.agent,
                    "info",
                    "豆包当前统计来自本地 doubao_cli 轨迹（无 Token 字段，按会话与交互轮次计入）；豆包普通聊天桌面端数据在云端，未纳入本地扫描。",
                )
            )
        return out

    def _parse_trajectory(self, fp: Path, year: int) -> SessionRecord | None:
        # 典型路径：.../agent_mode/<uid>/workspace/.sessions/<session_id>/agents/<agent_id>/system/trajectory.jsonl
        parts = fp.parts
        sid = fp.parent.parent.name
        if ".sessions" in parts:
            idx = parts.index(".sessions")
            if idx + 1 < len(parts):
                sid = f"{parts[idx + 1]}-{fp.parent.parent.name}"

        ts = fp.stat().st_mtime
        rec = SessionRecord(
            agent=self.agent,
            agent_label=self.label,
            session_id=f"doubao-{sid}",
            origin="cli",
            token_coverage="none",
            source_path=str(fp),
        )
        if not record_activity(rec, ts, year, count=0):
            return None

        turns = 0
        for obj in iter_jsonl(fp):
            role = str(obj.get("role") or "").lower()
            txt = extract_text_from_content(obj.get("content"))
            if role == "user":
                analyze_user_text(txt, rec.signals)
                turns += 1
            elif role == "assistant":
                rec.signals.assistant_messages += 1
                turns += 1

        if turns == 0:
            return None
        rec.request_count = max(1, rec.signals.assistant_messages)
        record_activity(rec, ts, year, count=rec.request_count)
        return rec
