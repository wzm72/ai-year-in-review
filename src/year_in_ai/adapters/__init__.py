"""适配器注册表。"""

from __future__ import annotations

from .antigravity import AntigravityAdapter
from .base import BaseAdapter
from .claude_qoder import ClaudeAdapter, QoderAdapter
from .cline import ClineAdapter
from .codex import CodexAdapter
from .copilot import CopilotAdapter
from .cursor import CursorAdapter
from .doubao import DoubaoAdapter
from .kiro import KiroAdapter
from .others import GenericJsonlAdapter, OneCollabAdapter


def build_adapters() -> dict[str, BaseAdapter]:
    """返回所有受支持 AI 工具的适配器实例映射。"""
    return {
        "codex": CodexAdapter(),
        "antigravity": AntigravityAdapter(),
        "claude": ClaudeAdapter(),
        "qoder": QoderAdapter(),
        "cursor": CursorAdapter(),
        "copilot": CopilotAdapter(),
        "doubao": DoubaoAdapter(),
        "kiro": KiroAdapter(),
        "cline": ClineAdapter(),
        "kimi": GenericJsonlAdapter("kimi", "Kimi Code"),
        "grok": GenericJsonlAdapter("grok", "Grok"),
        "minimax": GenericJsonlAdapter("minimax", "MiniMax Code"),
        "zcode": GenericJsonlAdapter("zcode", "ZCode"),
        "trae": GenericJsonlAdapter("trae", "TRAE"),
        "one_collab": OneCollabAdapter(),
    }
