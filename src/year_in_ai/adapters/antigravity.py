"""Antigravity 适配器：解析 ~/.gemini/antigravity(-cli)/brain/**/transcript.jsonl。"""

from __future__ import annotations

from pathlib import Path

from ..cache import ScanCache
from ..keywords import analyze_user_text
from ..models import AdapterOutput, ScanNotice, SessionRecord, TokenStats
from ..pricing import estimate_cost_usd
from .base import (
    BaseAdapter,
    extract_text_from_content,
    iter_jsonl,
    parse_timestamp,
    record_activity,
    walk_files,
)


class AntigravityAdapter(BaseAdapter):
    """扫描 Antigravity CLI 与 Desktop 的对话转录日志。"""

    agent = "antigravity"
    label = "Antigravity"

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        out = AdapterOutput(agent=self.agent, scanned_roots=[str(r) for r in roots])
        for root in roots:
            brain_dir = root / "brain"
            if not brain_dir.exists():
                continue
            origin = "cli" if "cli" in root.name.lower() else "desktop"
            for fp in walk_files(brain_dir):
                if fp.name != "transcript.jsonl":
                    continue
                if cache:
                    cached = cache.get(fp, year)
                    if cached is not None:
                        out.sessions.extend(cached)
                        continue
                try:
                    rec = self._parse_file(fp, origin, year)
                except PermissionError:
                    out.notices.append(ScanNotice(self.agent, "warning", f"无权限读取：{fp}"))
                    continue
                except Exception:
                    continue
                recs = [rec] if rec is not None else []
                if cache:
                    cache.put(fp, year, recs)
                out.sessions.extend(recs)
        return out

    def _parse_file(self, fp: Path, origin: str, year: int) -> SessionRecord | None:
        # 路径形态：.../brain/<conversation_id>/.system_generated/logs/transcript.jsonl
        conv_id = fp.parent.parent.parent.name if fp.parent.name == "logs" else fp.parent.name
        rec = SessionRecord(
            agent=self.agent,
            agent_label=self.label,
            session_id=conv_id,
            origin=origin,
            token_coverage="full",
            source_path=str(fp),
        )
        fallback_ts = fp.stat().st_mtime
        has_year_hit = False

        for obj in iter_jsonl(fp):
            etype = str(obj.get("type") or "")
            ts = parse_timestamp(obj.get("created_at") or obj.get("timestamp")) or fallback_ts

            if etype == "USER_INPUT":
                if record_activity(rec, ts, year, count=0):
                    has_year_hit = True
                    txt = extract_text_from_content(obj.get("content"))
                    analyze_user_text(txt, rec.signals)
                continue

            if etype == "PLANNER_RESPONSE":
                in_raw = int(obj.get("input_tokens") or 0)
                out_tok = int(obj.get("output_tokens") or 0)
                cr = int(obj.get("cache_read_tokens") or 0)
                cw = int(obj.get("cache_write_tokens") or 0)
                if in_raw == 0 and out_tok == 0 and cr == 0 and cw == 0:
                    continue
                if not record_activity(rec, ts, year, count=1):
                    continue
                has_year_hit = True
                rec.signals.assistant_messages += 1
                model_name = str(obj.get("model") or "antigravity-unknown")
                rec.models[model_name] = rec.models.get(model_name, 0) + 1
                rec.request_count += 1
                # Antigravity 的 input_tokens 与 cache_read_tokens 分开计数或含缓存，按非负保护处理
                in_net = max(0, in_raw - cr) if in_raw >= cr and cr > 0 else in_raw
                rec.tokens.add(
                    TokenStats(
                        input_tokens=in_net,
                        output_tokens=out_tok,
                        cache_read_tokens=cr,
                        cache_write_tokens=cw,
                        cost_usd=estimate_cost_usd(model_name, in_net, out_tok, cr, cw),
                        has_token_data=True,
                    )
                )

        if not has_year_hit or (rec.request_count == 0 and rec.signals.user_messages == 0):
            return None
        return rec
