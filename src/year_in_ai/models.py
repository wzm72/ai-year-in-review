"""核心数据模型定义（跨平台采集、去重、双机合并与报告渲染共享）。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class TokenStats:
    """单次请求或汇总的 Token 用量。"""

    input_tokens: int = 0          # 输入 Token（含或不含缓存，按非负净值口径归集）
    output_tokens: int = 0         # 输出 Token
    cache_read_tokens: int = 0     # 命中缓存读取 Token
    cache_write_tokens: int = 0    # 缓存写入 Token
    cost_usd: float = 0.0          # 估算或原生记录费用（美元）
    has_token_data: bool = False   # 该记录是否包含真实落盘的 Token 数据

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens + self.cache_read_tokens + self.cache_write_tokens

    def add(self, other: "TokenStats") -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_tokens += other.cache_read_tokens
        self.cache_write_tokens += other.cache_write_tokens
        self.cost_usd += other.cost_usd
        if other.has_token_data:
            self.has_token_data = True


@dataclass
class TextSignals:
    """本地关键词统计信号（仅存计数，不落盘任何聊天原文）。"""

    user_messages: int = 0         # 用户发言条数
    assistant_messages: int = 0    # AI 回复条数
    thanks_count: int = 0          # 致谢/礼貌词命中次数
    redirect_count: int = 0        # 纠偏/重来词命中次数
    approve_count: int = 0         # 确认/推进词命中次数

    def add(self, other: "TextSignals") -> None:
        self.user_messages += other.user_messages
        self.assistant_messages += other.assistant_messages
        self.thanks_count += other.thanks_count
        self.redirect_count += other.redirect_count
        self.approve_count += other.approve_count


@dataclass
class SessionRecord:
    """单个 AI 会话的标准化摘要记录（用于聚合与双机去重合并）。"""

    agent: str                                 # 规范工具标识（如 codex / cursor / agy / kiro）
    agent_label: str                           # 展示名称（如 Codex / Cursor / Antigravity）
    session_id: str                            # 会话唯一 ID（跨来源去重键）
    origin: str = "cli"                        # 来源形态（cli / ide / desktop / extension）
    project: str = ""                          # 归属项目路径或名称
    models: dict[str, int] = field(default_factory=dict)  # 模型名 -> 请求次数
    day_requests: dict[str, int] = field(default_factory=dict)  # YYYY-MM-DD -> 请求/轮次数
    hour_requests: dict[int, int] = field(default_factory=dict) # 0..23 本地小时 -> 活跃次数
    first_ts: float = 0.0                      # 会话最早 Unix 秒时间戳
    last_ts: float = 0.0                       # 会话最晚 Unix 秒时间戳
    request_count: int = 0                     # 请求或交互轮次
    tokens: TokenStats = field(default_factory=TokenStats)  # Token 汇总
    signals: TextSignals = field(default_factory=TextSignals)  # 关键词特征计数
    token_coverage: str = "full"               # Token 口径：full / partial / none
    source_path: str = ""                      # 命中文件或目录来源（仅内部诊断，不入公开摘要）

    def to_snapshot_dict(self) -> dict[str, Any]:
        """导出为可跨机合并的轻量 JSON 字典（不含隐私原文）。"""
        return {
            "agent": self.agent,
            "agent_label": self.agent_label,
            "session_id": self.session_id,
            "origin": self.origin,
            "project": self.project,
            "models": self.models,
            "day_requests": self.day_requests,
            "hour_requests": {str(k): v for k, v in self.hour_requests.items()},
            "first_ts": self.first_ts,
            "last_ts": self.last_ts,
            "request_count": self.request_count,
            "tokens": asdict(self.tokens),
            "signals": asdict(self.signals),
            "token_coverage": self.token_coverage,
        }

    @classmethod
    def from_snapshot_dict(cls, data: dict[str, Any]) -> "SessionRecord":
        """从双机合并快照 JSON 还原 SessionRecord。"""
        tok = data.get("tokens") or {}
        sig = data.get("signals") or {}
        hr_raw = data.get("hour_requests") or {}
        return cls(
            agent=str(data.get("agent", "unknown")),
            agent_label=str(data.get("agent_label", data.get("agent", "Unknown"))),
            session_id=str(data.get("session_id", "")),
            origin=str(data.get("origin", "cli")),
            project=str(data.get("project", "")),
            models={str(k): int(v) for k, v in (data.get("models") or {}).items()},
            day_requests={str(k): int(v) for k, v in (data.get("day_requests") or {}).items()},
            hour_requests={int(k): int(v) for k, v in hr_raw.items()},
            first_ts=float(data.get("first_ts") or 0.0),
            last_ts=float(data.get("last_ts") or 0.0),
            request_count=int(data.get("request_count") or 0),
            tokens=TokenStats(
                input_tokens=int(tok.get("input_tokens") or 0),
                output_tokens=int(tok.get("output_tokens") or 0),
                cache_read_tokens=int(tok.get("cache_read_tokens") or 0),
                cache_write_tokens=int(tok.get("cache_write_tokens") or 0),
                cost_usd=float(tok.get("cost_usd") or 0.0),
                has_token_data=bool(tok.get("has_token_data", False)),
            ),
            signals=TextSignals(
                user_messages=int(sig.get("user_messages") or 0),
                assistant_messages=int(sig.get("assistant_messages") or 0),
                thanks_count=int(sig.get("thanks_count") or 0),
                redirect_count=int(sig.get("redirect_count") or 0),
                approve_count=int(sig.get("approve_count") or 0),
            ),
            token_coverage=str(data.get("token_coverage", "full")),
        )


@dataclass
class ExtraMetric:
    """工具专属亮点指标（如 Cursor AI 代码提交统计、One 交接/审查数）。"""

    source: str     # 指标归属来源（cursor / one）
    key: str        # 指标键名
    label: str      # 中文展示名
    value: int      # 指标数值


@dataclass
class ScanNotice:
    """扫描过程中的提示或跳过说明（如 macOS 权限跳过、无 Token 口径说明）。"""

    agent: str
    level: str      # info / warning
    message: str


@dataclass
class AdapterOutput:
    """单个适配器扫描后的返回容器。"""

    agent: str
    scanned_roots: list[str] = field(default_factory=list)
    sessions: list[SessionRecord] = field(default_factory=list)
    extras: list[ExtraMetric] = field(default_factory=list)
    notices: list[ScanNotice] = field(default_factory=list)
