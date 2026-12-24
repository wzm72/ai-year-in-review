"""Cursor 三源联合适配器（state.vscdb + ai-code-tracking.db + agent-transcripts）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..cache import ScanCache
from ..keywords import analyze_user_text, normalize_project_name
from ..models import AdapterOutput, ExtraMetric, ScanNotice, SessionRecord, TokenStats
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


class CursorAdapter(BaseAdapter):
    """流式只读解析 Cursor 桌面端 state.vscdb、AI 代码追踪库与 Agent 转录文件。"""

    agent = "cursor"
    label = "Cursor"

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        out = AdapterOutput(agent=self.agent, scanned_roots=[str(r) for r in roots])
        sessions_by_id: dict[str, SessionRecord] = {}
        workspace_projects: dict[str, str] = {}

        # 1. 解析 workspaceStorage/*/workspace.json，建立 workspaceId -> 项目名映射
        for root in roots:
            ws_root = root / "workspaceStorage"
            if not ws_root.exists():
                continue
            for ws_dir in ws_root.iterdir():
                wj = ws_dir / "workspace.json"
                if not wj.is_file():
                    continue
                try:
                    data = json.loads(wj.read_text(encoding="utf-8", errors="ignore"))
                    folder = data.get("folder") or data.get("workspace") or ""
                    if isinstance(folder, str) and folder:
                        workspace_projects[ws_dir.name] = normalize_project_name(folder)
                except Exception:
                    continue

        # 2. 流式扫描 globalStorage/state.vscdb（按文件 mtime+size 缓存，避免重复读 1GB+ 主库）
        vscdb_found = False
        for root in roots:
            db_path = root / "globalStorage" / "state.vscdb"
            if not db_path.is_file():
                continue
            vscdb_found = True
            if cache:
                cached = cache.get(db_path, year)
                if cached is not None:
                    for s in cached:
                        sessions_by_id[s.session_id] = s
                    continue
            try:
                parsed = self._scan_state_vscdb(db_path, workspace_projects, year)
            except PermissionError:
                out.notices.append(ScanNotice(self.agent, "warning", f"无权限读取 Cursor 主库：{db_path}"))
                continue
            except Exception as exc:
                out.notices.append(ScanNotice(self.agent, "warning", f"读取 Cursor 主库失败：{exc}"))
                continue
            if cache:
                cache.put(db_path, year, parsed)
            for s in parsed:
                sessions_by_id[s.session_id] = s

        # 3. 扫描 ~/.cursor/ai-tracking/ai-code-tracking.db（AI 代码追踪与打分提交亮点指标）
        for root in roots:
            atdb = root / "ai-tracking" / "ai-code-tracking.db"
            if atdb.is_file():
                self._scan_ai_tracking(atdb, out)

        # 4. 扫描 ~/.cursor/projects/*/agent-transcripts/*/*.jsonl（按 session UUID 去重补充）
        for root in roots:
            proj_dir = root / "projects"
            if not proj_dir.exists():
                continue
            for fp in walk_files(proj_dir):
                if fp.suffix.lower() != ".jsonl" or "agent-transcripts" not in fp.parts:
                    continue
                sid = fp.stem
                if sid in sessions_by_id:
                    continue
                if cache:
                    cached = cache.get(fp, year)
                    if cached is not None:
                        for s in cached:
                            sessions_by_id[s.session_id] = s
                        continue
                try:
                    rec = self._scan_agent_transcript(fp, year)
                except Exception:
                    continue
                recs = [rec] if rec is not None else []
                if cache:
                    cache.put(fp, year, recs)
                if rec is not None:
                    sessions_by_id[rec.session_id] = rec

        out.sessions.extend(sessions_by_id.values())
        if vscdb_found and out.sessions:
            out.notices.append(
                ScanNotice(
                    agent=self.agent,
                    level="info",
                    message="Cursor 本地仅部分对话气泡落盘了 tokenCount；算力总额仅累加已记录 Token，未落盘请求如实计入会数与交互轮次。",
                )
            )
        return out

    def _scan_state_vscdb(
        self,
        db_path: Path,
        workspace_projects: dict[str, str],
        year: int,
    ) -> list[SessionRecord]:
        results: dict[str, SessionRecord] = {}
        composer_meta: dict[str, tuple[float, str, str]] = {}  # cid -> (ts, project, model)

        with open_sqlite_readonly(db_path) as conn:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}

            # 2a. 先读轻量 composerHeaders 获取全量会话与归属工作区
            if "composerHeaders" in tables:
                cur = conn.execute("SELECT composerId, workspaceId, createdAt, lastUpdatedAt FROM composerHeaders")
                for cid, ws_id, c_at, u_at in cur:
                    if not cid:
                        continue
                    ts = parse_timestamp(c_at) or parse_timestamp(u_at) or 0.0
                    proj = workspace_projects.get(str(ws_id or ""), "")
                    composer_meta[str(cid)] = (ts, proj, "")

            if "cursorDiskKV" not in tables:
                return []

            # 2b. 流式扫描 composerData:* 补充模型与时间戳
            cur = conn.execute("SELECT key, value FROM cursorDiskKV WHERE key LIKE 'composerData:%'")
            for key, raw_val in cur:
                if not raw_val:
                    continue
                cid = str(key).split(":", 1)[1]
                try:
                    val = raw_val.decode("utf-8", "ignore") if isinstance(raw_val, bytes) else str(raw_val)
                    obj = json.loads(val)
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue
                ts = parse_timestamp(obj.get("createdAt")) or parse_timestamp(obj.get("lastUpdatedAt")) or 0.0
                mc = obj.get("modelConfig")
                model_name = str(mc.get("modelName") or "") if isinstance(mc, dict) else ""
                prev_ts, prev_proj, prev_model = composer_meta.get(cid, (0.0, "", ""))
                composer_meta[cid] = (ts or prev_ts, prev_proj, model_name or prev_model)

            # 按 composerMeta 预先筛出命中目标年份的会话骨架
            for cid, (ts, proj, model_name) in composer_meta.items():
                if ts <= 0:
                    continue
                rec = SessionRecord(
                    agent=self.agent,
                    agent_label=self.label,
                    session_id=cid,
                    origin="ide",
                    project=proj,
                    token_coverage="partial",
                    source_path=str(db_path),
                )
                if record_activity(rec, ts, year, count=0):
                    if model_name and model_name != "default":
                        rec.models[model_name] = 0
                    results[cid] = rec

            # 2c. 流式扫描 bubbleId:*（4 万+ 行逐行消费，保持低内存占用）
            cur = conn.execute("SELECT key, value FROM cursorDiskKV WHERE key LIKE 'bubbleId:%'")
            for key, raw_val in cur:
                if not raw_val:
                    continue
                parts = str(key).split(":")
                if len(parts) < 3:
                    continue
                cid = parts[1]
                try:
                    val = raw_val.decode("utf-8", "ignore") if isinstance(raw_val, bytes) else str(raw_val)
                    obj: dict[str, Any] = json.loads(val)
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue

                meta_ts, meta_proj, meta_model = composer_meta.get(cid, (0.0, "", ""))
                ts = parse_timestamp(obj.get("createdAt")) or meta_ts
                if not ts:
                    continue

                rec = results.get(cid)
                if rec is None:
                    tmp = SessionRecord(
                        agent=self.agent,
                        agent_label=self.label,
                        session_id=cid,
                        origin="ide",
                        project=meta_proj,
                        token_coverage="partial",
                        source_path=str(db_path),
                    )
                    if not record_activity(tmp, ts, year, count=0):
                        continue
                    results[cid] = tmp
                    rec = tmp
                else:
                    if not record_activity(rec, ts, year, count=0):
                        continue

                btype = obj.get("type")
                if btype == 1:
                    txt = str(obj.get("text") or "")
                    analyze_user_text(txt, rec.signals)
                elif btype == 2:
                    rec.signals.assistant_messages += 1
                    rec.request_count += 1
                    record_activity(rec, ts, year, count=1)
                    mi = obj.get("modelInfo")
                    mname = (
                        str(mi.get("modelName") or "") if isinstance(mi, dict) else ""
                    ) or meta_model or "cursor-unknown"
                    if mname and mname != "default":
                        rec.models[mname] = rec.models.get(mname, 0) + 1
                    tc = obj.get("tokenCount")
                    if isinstance(tc, dict):
                        in_t = int(tc.get("inputTokens") or 0)
                        out_t = int(tc.get("outputTokens") or 0)
                        if in_t > 0 or out_t > 0:
                            rec.tokens.add(
                                TokenStats(
                                    input_tokens=in_t,
                                    output_tokens=out_t,
                                    cost_usd=estimate_cost_usd(mname, in_t, out_t),
                                    has_token_data=True,
                                )
                            )

        final: list[SessionRecord] = []
        for rec in results.values():
            # 清理 0 次占位模型键
            rec.models = {k: v for k, v in rec.models.items() if v > 0}
            if rec.request_count == 0 and rec.signals.user_messages == 0:
                # 若仅存在 composerHeader 但无气泡，也按 1 次会话活跃保留
                if rec.first_ts > 0:
                    rec.request_count = 1
                    record_activity(rec, rec.first_ts, year, count=1)
                    final.append(rec)
            else:
                final.append(rec)
        return final

    def _scan_ai_tracking(self, db_path: Path, out: AdapterOutput) -> None:
        try:
            with open_sqlite_readonly(db_path) as conn:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                if "ai_code_hashes" in tables:
                    cnt = int(conn.execute("SELECT COUNT(*) FROM ai_code_hashes").fetchone()[0] or 0)
                    if cnt > 0:
                        out.extras.append(ExtraMetric("cursor", "ai_code_hashes", "Cursor 追踪 AI 生成代码片段", cnt))
                if "scored_commits" in tables:
                    cnt = int(conn.execute("SELECT COUNT(*) FROM scored_commits").fetchone()[0] or 0)
                    if cnt > 0:
                        out.extras.append(ExtraMetric("cursor", "scored_commits", "Cursor 评估 AI 参与提交", cnt))
        except Exception:
            return

    def _scan_agent_transcript(self, fp: Path, year: int) -> SessionRecord | None:
        ts = fp.stat().st_mtime
        rec = SessionRecord(
            agent=self.agent,
            agent_label=self.label,
            session_id=fp.stem,
            origin="cli",
            token_coverage="none",
            source_path=str(fp),
        )
        if not record_activity(rec, ts, year, count=0):
            return None
        for obj in iter_jsonl(fp):
            role = str(obj.get("role") or "").lower()
            msg = obj.get("message")
            txt = extract_text_from_content(msg.get("content") if isinstance(msg, dict) else msg)
            if role == "user":
                analyze_user_text(txt, rec.signals)
            elif role == "assistant":
                rec.signals.assistant_messages += 1
                rec.request_count += 1
        if rec.request_count == 0 and rec.signals.user_messages == 0:
            return None
        record_activity(rec, ts, year, count=max(1, rec.request_count))
        return rec
