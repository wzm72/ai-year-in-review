"""Kiro 适配器：解析 Kiro/User/globalStorage/kiro.kiroagent/*/*.chat JSON 文件。"""

from __future__ import annotations

import json
from pathlib import Path

from ..cache import ScanCache
from ..keywords import analyze_user_text
from ..models import AdapterOutput, ScanNotice, SessionRecord
from .base import BaseAdapter, extract_text_from_content, parse_timestamp, record_activity, walk_files


class KiroAdapter(BaseAdapter):
    """扫描 AWS Kiro IDE 的本地明文 .chat 会话文件。"""

    agent = "kiro"
    label = "Kiro"

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        out = AdapterOutput(agent=self.agent, scanned_roots=[str(r) for r in roots])
        for root in roots:
            for fp in walk_files(root):
                if fp.suffix.lower() != ".chat":
                    continue
                if cache:
                    cached = cache.get(fp, year)
                    if cached is not None:
                        out.sessions.extend(cached)
                        continue
                try:
                    rec = self._parse_chat(fp, year)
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
                    "Kiro .chat 文件本地未落盘 Token 用量，已完整计入会数、交互轮次、活跃日与文本特征。",
                )
            )
        return out

    def _parse_chat(self, fp: Path, year: int) -> SessionRecord | None:
        data = json.loads(fp.read_text(encoding="utf-8", errors="ignore"))
        if not isinstance(data, dict):
            return None
        meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        sid = str(data.get("executionId") or fp.stem)
        ts = parse_timestamp(meta.get("startTime")) or parse_timestamp(meta.get("endTime")) or fp.stat().st_mtime

        rec = SessionRecord(
            agent=self.agent,
            agent_label=self.label,
            session_id=f"kiro-{sid}",
            origin="ide",
            token_coverage="none",
            source_path=str(fp),
        )
        if not record_activity(rec, ts, year, count=0):
            return None

        model_id = str(meta.get("modelId") or "")
        chat = data.get("chat")
        if isinstance(chat, list):
            for item in chat:
                if not isinstance(item, dict):
                    continue
                role = str(item.get("role") or "").lower()
                txt = extract_text_from_content(item.get("content"))
                if role in ("human", "user"):
                    analyze_user_text(txt, rec.signals)
                elif role in ("bot", "assistant"):
                    rec.signals.assistant_messages += 1
                    rec.request_count += 1

        if rec.request_count == 0 and rec.signals.user_messages == 0:
            return None
        rec.request_count = max(1, rec.request_count)
        if model_id and model_id != "auto":
            rec.models[model_id] = rec.request_count
        record_activity(rec, ts, year, count=rec.request_count)
        return rec
