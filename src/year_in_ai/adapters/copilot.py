"""GitHub Copilot 适配器：支持 VS Code chatSessions、Copilot CLI 与 JetBrains 会话活跃目录。"""

from __future__ import annotations

import json
from pathlib import Path

from ..cache import ScanCache
from ..keywords import analyze_user_text, normalize_project_name
from ..models import AdapterOutput, ScanNotice, SessionRecord
from .base import BaseAdapter, iter_jsonl, parse_timestamp, record_activity


class CopilotAdapter(BaseAdapter):
    """扫描 VS Code / Copilot CLI / JetBrains 本地 Copilot 会话记录。"""

    agent = "copilot"
    label = "GitHub Copilot"

    def scan(
        self,
        roots: list[Path],
        year: int,
        cache: ScanCache | None = None,
    ) -> AdapterOutput:
        out = AdapterOutput(agent=self.agent, scanned_roots=[str(r) for r in roots])
        has_vscode = False
        has_jetbrains_nitrite = False

        for root in roots:
            low = str(root).lower()

            # 1. VS Code workspaceStorage/*/chatSessions/*.json(l)
            if root.name.lower() == "workspacestorage":
                for ws_dir in self._safe_iterdir(root):
                    if not ws_dir.is_dir():
                        continue
                    chat_dir = ws_dir / "chatSessions"
                    if not chat_dir.is_dir():
                        continue
                    project = self._read_workspace_project(ws_dir)
                    for fp in self._safe_iterdir(chat_dir):
                        if fp.suffix.lower() not in (".json", ".jsonl"):
                            continue
                        if cache:
                            cached = cache.get(fp, year)
                            if cached is not None:
                                if cached:
                                    has_vscode = True
                                out.sessions.extend(cached)
                                continue
                        try:
                            rec = self._parse_vscode_chat(fp, project, year)
                        except Exception:
                            continue
                        recs = [rec] if rec is not None else []
                        if recs:
                            has_vscode = True
                        if cache:
                            cache.put(fp, year, recs)
                        out.sessions.extend(recs)
                continue

            # 2. JetBrains / Android Studio github-copilot/ai/*-sessions/<id>
            if "github-copilot" in low:
                ai_dir = root / "ai"
                if ai_dir.is_dir():
                    for sub_name in ("chat-agent-sessions", "bg-agent-sessions"):
                        sub = ai_dir / sub_name
                        if not sub.is_dir():
                            continue
                        for sess_dir in self._safe_iterdir(sub):
                            if not sess_dir.is_dir():
                                continue
                            try:
                                ts = sess_dir.stat().st_mtime
                            except OSError:
                                continue
                            rec = SessionRecord(
                                agent=self.agent,
                                agent_label=self.label,
                                session_id=f"jb-{sess_dir.name}",
                                origin="ide",
                                token_coverage="none",
                                source_path=str(sess_dir),
                            )
                            if record_activity(rec, ts, year, count=1):
                                rec.request_count = 1
                                out.sessions.append(rec)
                                has_jetbrains_nitrite = True
                continue

            # 3. Copilot CLI ~/.copilot/session-state 或 logs
            sess_state = root / "session-state"
            if sess_state.is_dir():
                for fp in sess_state.rglob("*.jsonl"):
                    try:
                        rec = self._parse_cli_jsonl(fp, year)
                    except Exception:
                        continue
                    if rec is not None:
                        out.sessions.append(rec)

        if has_vscode:
            out.notices.append(
                ScanNotice(
                    self.agent,
                    "info",
                    "VS Code GitHub Copilot 仅在本地落盘会话与对话内容，不含 Token 用量，已计入会数与交互轮次。",
                )
            )
        if has_jetbrains_nitrite:
            out.notices.append(
                ScanNotice(
                    self.agent,
                    "info",
                    "JetBrains / Android Studio Copilot 使用 Nitrite/Xodus 专有库，当前按会话目录时间统计活跃会数，未拆解内部消息与 Token。",
                )
            )
        return out

    def _safe_iterdir(self, path: Path) -> list[Path]:
        try:
            return list(path.iterdir())
        except OSError:
            return []

    def _read_workspace_project(self, ws_dir: Path) -> str:
        wj = ws_dir / "workspace.json"
        if not wj.is_file():
            return ""
        try:
            data = json.loads(wj.read_text(encoding="utf-8", errors="ignore"))
            folder = data.get("folder") or data.get("workspace") or ""
            return normalize_project_name(folder) if isinstance(folder, str) else ""
        except Exception:
            return ""

    def _parse_vscode_chat(self, fp: Path, project: str, year: int) -> SessionRecord | None:
        if fp.suffix.lower() == ".jsonl":
            return self._parse_cli_jsonl(fp, year, project=project, origin="ide")
        data = json.loads(fp.read_text(encoding="utf-8", errors="ignore"))
        if not isinstance(data, dict):
            return None
        sid = str(data.get("sessionId") or fp.stem)
        rec = SessionRecord(
            agent=self.agent,
            agent_label=self.label,
            session_id=f"vscode-{sid}",
            origin="ide",
            project=project,
            token_coverage="none",
            source_path=str(fp),
        )
        base_ts = parse_timestamp(data.get("creationDate")) or parse_timestamp(data.get("lastMessageDate")) or fp.stat().st_mtime
        requests = data.get("requests")
        has_hit = False
        if isinstance(requests, list) and requests:
            for req in requests:
                if not isinstance(req, dict):
                    continue
                ts = parse_timestamp(req.get("timestamp")) or base_ts
                if not record_activity(rec, ts, year, count=1):
                    continue
                has_hit = True
                rec.request_count += 1
                msg = req.get("message")
                if isinstance(msg, dict):
                    txt = str(msg.get("text") or "")
                    analyze_user_text(txt, rec.signals)
                elif isinstance(msg, str):
                    analyze_user_text(msg, rec.signals)
                if req.get("response"):
                    rec.signals.assistant_messages += 1
                m = req.get("modelId")
                if isinstance(m, str) and m:
                    rec.models[m] = rec.models.get(m, 0) + 1
        elif record_activity(rec, base_ts, year, count=1):
            # 空请求会话忽略，避免误计未发问的草稿标签页
            return None
        return rec if has_hit else None

    def _parse_cli_jsonl(self, fp: Path, year: int, project: str = "", origin: str = "cli") -> SessionRecord | None:
        rec = SessionRecord(
            agent=self.agent,
            agent_label=self.label,
            session_id=f"copilot-{fp.stem}",
            origin=origin,
            project=project,
            token_coverage="none",
            source_path=str(fp),
        )
        fallback_ts = fp.stat().st_mtime
        has_hit = False
        for obj in iter_jsonl(fp):
            ts = parse_timestamp(obj.get("timestamp") or obj.get("createdAt")) or fallback_ts
            role = str(obj.get("role") or obj.get("type") or "").lower()
            if role in ("user", "user.message"):
                if record_activity(rec, ts, year, count=1):
                    has_hit = True
                    rec.request_count += 1
                    txt = str(obj.get("content") or obj.get("text") or "")
                    analyze_user_text(txt, rec.signals)
            elif role in ("assistant", "assistant.message"):
                if record_activity(rec, ts, year, count=0):
                    has_hit = True
                    rec.signals.assistant_messages += 1
        return rec if has_hit else None
