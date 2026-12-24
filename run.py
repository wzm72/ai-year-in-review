#!/usr/bin/env python3
"""便捷启动与 PyInstaller 打包统一入口。"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

if not getattr(sys, "frozen", False):
    ROOT = Path(__file__).resolve().parent
    SRC = ROOT / "src"
    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))

from year_in_ai.cli import main  # noqa: E402


def _run() -> int:
    try:
        return main()
    except KeyboardInterrupt:
        return 130
    except Exception:
        traceback.print_exc()
        # 打包为独立可执行文件被双击运行时，出错暂停等待确认，避免窗口一闪而退
        if getattr(sys, "frozen", False) and sys.stdin and sys.stdin.isatty():
            input("\n运行出现异常，请截图以上信息；按回车键关闭窗口...")
        return 1


if __name__ == "__main__":
    raise SystemExit(_run())
