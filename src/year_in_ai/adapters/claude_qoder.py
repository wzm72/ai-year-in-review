"""Claude Code 与 Qoder / Qoder CN 共享适配器（兼容同源 JSONL，按 message.id 去重）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..cache import ScanCache
from ..keywords import analyze_user_text, normalize_project_name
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


class _ClaudeStyleJsonlAdapter(BaseAdapter):
    """解析 Claude Code / Qoder 风格项目 JSONL 会话日志。"""

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        out = AdapterOutput(agent=self.agent, scanned_roots=[str(r) for r in roots])
        for root in roots:
            origin = "desktop" if "claude-code-sessions" in str(root).lower() else "cli"
            target_dir = root / "projects" if (root / "projects").exists() else root
            for fp in walk_files(target_dir):
                if fp.suffix.lower() != ".jsonl":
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
        rec = SessionRecord(
            agent=self.agent,
            agent_label=self.label,
            session_id=fp.stem,
            origin=origin,
            project=normalize_project_name(fp.parent.name),
            token_coverage="full",
            source_path=str(fp),
        )
        fallback_ts = fp.stat().st_mtime
        has_year_hit = False

        # Claude / Qoder 同一轮回复的多个内容块会共享同一个 message.id，去重取最后/最大输出值
        dedup_turns: dict[str, tuple[float, str, int, int, int, int]] = {}
        anon_idx = 0

        for obj in iter_jsonl(fp):
            sid = obj.get("sessionId")
            if isinstance(sid, str) and sid:
                # 子 Agent 日志文件（agent-*.jsonl）与主会话共享 sessionId，拼接文件名避免去重覆盖
                rec.session_id = f"{sid}:{fp.stem}" if fp.stem.startswith("agent-") else sid
            cwd = obj.get("cwd")
            if isinstance(cwd, str) and cwd:
                proj = normalize_project_name(cwd)
                if proj:
                    rec.project = proj

            etype = obj.get("type")
            ts = parse_timestamp(obj.get("timestamp")) or fallback_ts
            msg: dict[str, Any] = obj.get("message") if isinstance(obj.get("message"), dict) else {}

            if etype == "user" and not obj.get("isMeta"):
                if record_activity(rec, ts, year, count=0):
                    has_year_hit = True
                    txt = extract_text_from_content(msg.get("content"))
                    analyze_user_text(txt, rec.signals)
                continue

            if etype == "assistant":
                usage = msg.get("usage")
                if not isinstance(usage, dict):
                    continue
                in_tok = int(usage.get("input_tokens") or 0)
                out_tok = int(usage.get("output_tokens") or 0)
                cr = int(usage.get("cache_read_input_tokens") or 0)
                cw = int(usage.get("cache_creation_input_tokens") or 0)
                if in_tok == 0 and out_tok == 0 and cr == 0 and cw == 0:
                    continue
                model_name = str(msg.get("model") or f"{self.agent}-unknown")
                mid = str(msg.get("id") or usage.get("request_id") or "")
                if not mid:
                    anon_idx += 1
                    mid = f"anon-{anon_idx}"
                prev = dedup_turns.get(mid)
                if prev is None or out_tok >= prev[3]:
                    dedup_turns[mid] = (ts, model_name, in_tok, out_tok, cr, cw)

        for ts, model_name, in_tok, out_tok, cr, cw in dedup_turns.values():
            if not record_activity(rec, ts, year, count=1):
                continue
            has_year_hit = True
            rec.signals.assistant_messages += 1
            rec.models[model_name] = rec.models.get(model_name, 0) + 1
            rec.request_count += 1
            rec.tokens.add(
                TokenStats(
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cache_read_tokens=cr,
                    cache_write_tokens=cw,
                    cost_usd=estimate_cost_usd(model_name, in_tok, out_tok, cr, cw),
                    has_token_data=True,
                )
            )

        if not has_year_hit or (rec.request_count == 0 and rec.signals.user_messages == 0):
            return None
        return rec


class ClaudeAdapter(_ClaudeStyleJsonlAdapter):
    agent = "claude"
    label = "Claude Code"


class QoderAdapter(_ClaudeStyleJsonlAdapter):
    agent = "qoder"
    label = "Qoder"
