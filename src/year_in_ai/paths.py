"""跨平台（Windows / macOS / Linux）目录解析与多账号隔离目录自动发现。"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterable


def is_windows() -> bool:
    return sys.platform == "win32"


def is_macos() -> bool:
    return sys.platform == "darwin"


def expand_path(raw: str | Path) -> Path:
    """展开环境变量与用户主目录（兼容 Windows %VAR% 与 Unix $VAR / ~）。"""
    text = os.path.expandvars(str(raw))
    return Path(os.path.expanduser(text))


def roaming_app_dir() -> Path:
    """返回系统漫游应用数据目录（Windows %APPDATA% / macOS ~/Library/Application Support）。"""
    if is_windows():
        return Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
    if is_macos():
        return Path.home() / "Library" / "Application Support"
    return Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))


def local_app_dir() -> Path:
    """返回系统本地应用数据目录（Windows %LOCALAPPDATA% / macOS ~/Library/Application Support）。"""
    if is_windows():
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    if is_macos():
        return Path.home() / "Library" / "Application Support"
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))


def _dedupe_existing(paths: Iterable[Path]) -> list[Path]:
    """按解析后的规范路径去重，并仅保留实际存在的目录。"""
    seen: set[str] = set()
    result: list[Path] = []
    for p in paths:
        try:
            if not p.exists():
                continue
            key = os.path.normcase(str(p.resolve()))
        except OSError:
            continue
        if key not in seen:
            seen.add(key)
            result.append(p)
    return result


def discover_home_prefixed(prefixes: Iterable[str]) -> list[Path]:
    """扫描用户主目录下匹配多账号命名约定的目录（如 ~/.codex、~/.codex-2）。"""
    home = Path.home()
    found: list[Path] = []
    try:
        entries = list(home.iterdir())
    except OSError:
        return found
    for entry in entries:
        if not entry.is_dir():
            continue
        name = entry.name
        for pref in prefixes:
            if name == pref or name.startswith(pref + "-"):
                found.append(entry)
                break
    return found


def resolve_agent_roots(
    agent: str,
    custom_paths: dict[str, list[str]] | None = None,
) -> list[Path]:
    """返回指定 AI 工具在当前操作系统上的所有候选数据根目录（自动去重）。"""
    home = Path.home()
    roaming = roaming_app_dir()
    local = local_app_dir()
    candidates: list[Path] = []

    if agent == "codex":
        if env := os.environ.get("CODEX_HOME"):
            candidates.append(expand_path(env))
        candidates.extend(discover_home_prefixed([".codex"]))
    elif agent == "claude":
        if env := os.environ.get("CLAUDE_CONFIG_DIR"):
            candidates.append(expand_path(env))
        candidates.extend(discover_home_prefixed([".claude"]))
        # Claude Desktop 会话目录（Windows %APPDATA%\Claude / macOS ~/Library/Application Support/Claude）
        candidates.append(roaming / "Claude" / "claude-code-sessions")
    elif agent == "antigravity":
        if env := os.environ.get("CLI_AGENTS_AGY_HOME"):
            candidates.append(expand_path(env))
        candidates.extend([
            home / ".gemini" / "antigravity-cli",
            home / ".gemini" / "antigravity",
            home / ".gemini" / "antigravity-ide",
            home / ".gemini" / "antigravity-insiders",
        ])
    elif agent == "qoder":
        for var in ("QODER_CONFIG_DIR", "QODERCN_CONFIG_DIR"):
            if env := os.environ.get(var):
                candidates.append(expand_path(env))
        candidates.extend(discover_home_prefixed([".qoder", ".qoder-cn"]))
        candidates.extend([roaming / "Qoder" / "User", roaming / "QoderCN" / "User"])
    elif agent == "cursor":
        candidates.extend([
            roaming / "Cursor" / "User",
            home / ".cursor",
        ])
    elif agent == "copilot":
        candidates.extend([
            roaming / "Code" / "User" / "workspaceStorage",
            roaming / "Code - Insiders" / "User" / "workspaceStorage",
            home / ".copilot",
            local / "github-copilot",
        ])
        if is_macos():
            candidates.append(home / ".config" / "github-copilot")
    elif agent == "doubao":
        candidates.extend([
            local / "doubao_cli",
            roaming / "doubao_cli",
            home / ".local" / "share" / "doubao_cli",
            home / ".doubao",
        ])
    elif agent == "kiro":
        candidates.extend([
            roaming / "Kiro" / "User" / "globalStorage" / "kiro.kiroagent",
            home / ".kiro",
        ])
    elif agent == "cline":
        candidates.extend([
            roaming / "Code" / "User" / "globalStorage" / "saoudrizwan.claude-dev",
            roaming / "Code - Insiders" / "User" / "globalStorage" / "saoudrizwan.claude-dev",
            roaming / "Cursor" / "User" / "globalStorage" / "saoudrizwan.claude-dev",
            home / ".cline",
        ])
    elif agent == "kimi":
        for var in ("KIMI_CODE_HOME", "KIMI_HOME"):
            if env := os.environ.get(var):
                candidates.append(expand_path(env))
        candidates.extend(discover_home_prefixed([".kimi-code", ".kimi"]))
    elif agent == "grok":
        if env := os.environ.get("GROK_HOME"):
            candidates.append(expand_path(env))
        candidates.extend(discover_home_prefixed([".grok"]))
    elif agent == "minimax":
        for var in ("MINIMAX_DATA_DIR", "MAVIS_DATA_DIR"):
            if env := os.environ.get(var):
                candidates.append(expand_path(env))
        candidates.extend(discover_home_prefixed([".minimax", ".mavis"]))
    elif agent == "zcode":
        for var in ("ZCODE_DATA_BASE_DIR", "ZCODE_STORAGE_DIR"):
            if env := os.environ.get(var):
                candidates.append(expand_path(env))
        candidates.extend(discover_home_prefixed([".zcode"]))
    elif agent == "trae":
        for var in ("TRAECLI_HOME", "TRAE_HOME", "TRAEX_HOME"):
            if env := os.environ.get(var):
                candidates.append(expand_path(env))
        candidates.extend(discover_home_prefixed([".traecli", ".trae"]))
        candidates.extend([roaming / "Trae" / "User", roaming / "TRAE SOLO CN" / "User"])
    elif agent == "one_collab":
        candidates.append(roaming / "One")

    if custom_paths and agent in custom_paths:
        for raw in custom_paths[agent]:
            candidates.append(expand_path(raw))

    return _dedupe_existing(candidates)


def default_downloads_dir() -> Path:
    """返回当前系统的默认下载目录。"""
    return Path.home() / "Downloads"
