"""Codex 适配器：解析 ~/.codex/sessions 与 archived_sessions 下的 .jsonl / .jsonl.zst。"""

from __future__ import annotations

import os
from pathlib import Path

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


class CodexAdapter(BaseAdapter):
    """扫描 Codex CLI / Desktop / IDE 会话记录，精确去重累计 token_count 事件。"""

    agent = "codex"
    label = "Codex"

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        out = AdapterOutput(agent=self.agent, scanned_roots=[str(r) for r in roots])
        missing_zstd_warned = False

        for root in roots:
            scan_dirs = [d for d in (root / "sessions", root / "archived_sessions") if d.exists()]
            if not scan_dirs:
                continue
            for sdir in scan_dirs:
                for fp in walk_files(sdir):
                    name = fp.name.lower()
                    if not (name.endswith(".jsonl") or name.endswith(".jsonl.zst")):
                        continue
                    if cache:
                        cached = cache.get(fp, year)
                        if cached is not None:
                            out.sessions.extend(cached)
                            continue
                    try:
                        rec = self._parse_file(fp, year)
                    except RuntimeError as exc:
                        if str(exc) == "MISSING_ZSTANDARD":
                            if not missing_zstd_warned:
                                missing_zstd_warned = True
                                out.notices.append(
                                    ScanNotice(
                                        agent=self.agent,
                                        level="warning",
                                        message="未安装 zstandard，已跳过 Codex 的 .jsonl.zst 压缩历史（安装 zstandard 后可完整统计）。",
                                    )
                                )
                            continue
                        raise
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

    def _parse_file(self, fp: Path, year: int) -> SessionRecord | None:
        session_id = fp.stem.replace(".jsonl", "")
        origin = "cli"
        project = ""
        current_model = ""
        rec = SessionRecord(
            agent=self.agent,
            agent_label=self.label,
            session_id=session_id,
            origin=origin,
            token_coverage="full",
            source_path=str(fp),
        )

        # Codex 的 total_token_usage 是会话级累计值；记录上一次累计快照以防重复事件双算
        prev_total_tuple: tuple[int, int, int, int] | None = None
        fallback_ts = fp.stat().st_mtime
        has_year_hit = False

        for obj in iter_jsonl(fp):
            etype = obj.get("type")
            payload = obj.get("payload") if isinstance(obj.get("payload"), dict) else {}
            ts = parse_timestamp(obj.get("timestamp")) or fallback_ts

            if etype == "session_meta":
                sid = payload.get("id")
                if isinstance(sid, str) and sid:
                    rec.session_id = sid
                cwd = payload.get("cwd")
                if isinstance(cwd, str) and cwd:
                    project = normalize_project_name(cwd)
                src = str(payload.get("source") or payload.get("originator") or "").lower()
                if "desktop" in src:
                    rec.origin = "desktop"
                elif "vscode" in src or "cursor" in src or "ide" in src:
                    rec.origin = "ide"
                continue

            if etype == "turn_context":
                m = payload.get("model")
                if isinstance(m, str) and m:
                    current_model = m
                cwd = payload.get("cwd")
                if isinstance(cwd, str) and cwd and not project:
                    project = normalize_project_name(cwd)
                continue

            if etype == "response_item":
                role = payload.get("role")
                if role == "user":
                    if record_activity(rec, ts, year, count=0):
                        has_year_hit = True
                        txt = extract_text_from_content(payload.get("content"))
                        analyze_user_text(txt, rec.signals)
                elif role == "assistant":
                    if record_activity(rec, ts, year, count=0):
                        rec.signals.assistant_messages += 1
                continue

            if etype == "event_msg" and payload.get("type") == "token_count":
                info = payload.get("info")
                if not isinstance(info, dict):
                    continue
                tot = info.get("total_token_usage")
                last = info.get("last_token_usage")
                if isinstance(tot, dict):
                    cur_tuple = (
                        int(tot.get("input_tokens") or 0),
                        int(tot.get("cached_input_tokens") or 0),
                        int(tot.get("cache_write_input_tokens") or 0),
                        int(tot.get("output_tokens") or 0),
                    )
                    if cur_tuple == prev_total_tuple:
                        continue
                    if prev_total_tuple is not None:
                        d_in_raw = max(0, cur_tuple[0] - prev_total_tuple[0])
                        d_cr = max(0, cur_tuple[1] - prev_total_tuple[1])
                        d_cw = max(0, cur_tuple[2] - prev_total_tuple[2])
                        d_out = max(0, cur_tuple[3] - prev_total_tuple[3])
                    elif isinstance(last, dict):
                        d_in_raw = int(last.get("input_tokens") or 0)
                        d_cr = int(last.get("cached_input_tokens") or 0)
                        d_cw = int(last.get("cache_write_input_tokens") or 0)
                        d_out = int(last.get("output_tokens") or 0)
                    else:
                        d_in_raw, d_cr, d_cw, d_out = cur_tuple
                    prev_total_tuple = cur_tuple
                elif isinstance(last, dict):
                    d_in_raw = int(last.get("input_tokens") or 0)
                    d_cr = int(last.get("cached_input_tokens") or 0)
                    d_cw = int(last.get("cache_write_input_tokens") or 0)
                    d_out = int(last.get("output_tokens") or 0)
                else:
                    continue

                if d_in_raw == 0 and d_out == 0 and d_cr == 0 and d_cw == 0:
                    continue
                if not record_activity(rec, ts, year, count=1):
                    continue
                has_year_hit = True
                # Codex 的 input_tokens 已包含 cached_input_tokens，拆出净输入避免重复计总
                d_in_net = max(0, d_in_raw - d_cr)
                model_name = current_model or "codex-unknown"
                rec.models[model_name] = rec.models.get(model_name, 0) + 1
                rec.request_count += 1
                rec.tokens.add(
                    TokenStats(
                        input_tokens=d_in_net,
                        output_tokens=d_out,
                        cache_read_tokens=d_cr,
                        cache_write_tokens=d_cw,
                        cost_usd=estimate_cost_usd(model_name, d_in_net, d_out, d_cr, d_cw),
                        has_token_data=True,
                    )
                )

        if not has_year_hit or (rec.request_count == 0 and rec.signals.user_messages == 0):
            return None
        rec.project = project
        return rec
