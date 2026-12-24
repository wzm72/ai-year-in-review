"""纯本地中文/英文互动关键词统计与隐私脱敏工具。"""

from __future__ import annotations

import re
from pathlib import Path

from .models import TextSignals

# 礼貌/致谢类关键词（参考 One transcript_stats 设计并补充常见中文表达）
THANKS_PATTERNS = [
    "谢谢", "謝謝", "感谢", "感謝", "多谢", "多謝", "谢啦", "谢了",
    "辛苦了", "辛苦啦", "麻烦了", "厉害", "太棒了", "赞",
    "thank you", "thanks", "thx", "appreciate it",
]

# 纠偏/重来/打断类关键词
REDIRECT_PATTERNS = [
    "重来", "重來", "重新来", "重新写", "重新做", "不对", "不對",
    "搞错了", "理解错了", "方向错了", "别猜", "別猜", "不要猜",
    "撤销", "撤銷", "回滚", "回滾", "推倒", "停一下", "先停",
    "停下", "停手", "打住", "不是这样", "换个方案", "重写",
    "redo", "wrong", "revert", "undo", "rollback", "start over",
    "try again", "don't guess", "do not guess",
]

# 推进/确认类关键词
APPROVE_PATTERNS = [
    "好的", "好吧", "继续", "可以", "没问题", "确认", "提交",
    "明白", "知道了", "开始吧", "执行", "通过",
    "looks good", "lgtm", "proceed", "go ahead", "ship it",
]

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def analyze_user_text(text: str, signals: TextSignals) -> None:
    """对单条用户输入文本进行纯本地关键词计数，绝不保存原文。"""
    if not text:
        return
    signals.user_messages += 1
    # 跳过超长粘贴日志/代码，避免把源码中的词误计成口头禅
    sample = text[:600].strip()
    if not sample or sample.startswith("<") and len(sample) > 300:
        return
    low = sample.lower()
    if any(p in low for p in THANKS_PATTERNS):
        signals.thanks_count += 1
    if any(p in low for p in REDIRECT_PATTERNS):
        signals.redirect_count += 1
    if any(p in low for p in APPROVE_PATTERNS):
        signals.approve_count += 1


def normalize_project_name(raw_path: str) -> str:
    """将完整磁盘路径归一化为简洁易读的项目目录名（不暴露系统用户名）。"""
    if not raw_path:
        return ""
    s = raw_path.strip().rstrip("/\\")
    if not s:
        return ""
    # 处理 Claude/Qoder 风格编码目录名，例如 D--Projects-MyApp 或 C--Users-Alice-Documents
    if "--" in s and "/" not in s and "\\" not in s:
        parts = [p for p in s.split("-") if p]
        return parts[-1] if parts else s
    # 处理 file:/// URL
    if s.startswith("file://"):
        from urllib.parse import unquote, urlparse
        parsed = urlparse(s)
        s = unquote(parsed.path).lstrip("/")
    p = Path(s.replace("\\", "/"))
    name = p.name
    # 动态过滤当前系统用户名及常见非项目目录名，避免把主目录误计为项目
    ignored_names = {
        "users", "home", "desktop", "documents", "downloads",
        "administrator", "user", Path.home().name.lower(),
    }
    if len(name) <= 1 or name.endswith(":") or name.lower() in ignored_names:
        return ""
    return name


def redact_emails(text: str) -> str:
    """脱敏文本中的邮箱地址。"""
    return _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
