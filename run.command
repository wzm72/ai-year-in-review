#!/usr/bin/env bash
# macOS 源码目录一键运行脚本（支持访达双击或终端 ./run.command [参数]）

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

export PYTHONUTF8=1
VENV_PY="$SCRIPT_DIR/.venv/bin/python"

pause_on_error() {
    if [ -t 0 ] && [ -t 1 ]; then
        echo ""
        read -r -p "运行出现异常，按回车键关闭窗口..." _
    fi
}

find_python311() {
    local cand
    for cand in \
        python3.13 python3.12 python3.11 python3 \
        /opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 /opt/homebrew/bin/python3 \
        /usr/local/bin/python3.13 /usr/local/bin/python3.12 /usr/local/bin/python3.11 /usr/local/bin/python3 \
        /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
        "$HOME/.pyenv/shims/python3"
    do
        if command -v "$cand" >/dev/null 2>&1; then
            if "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
                command -v "$cand"
                return 0
            fi
        fi
    done
    return 1
}

if [ ! -x "$VENV_PY" ]; then
    echo "[INFO] 未找到 .venv，正在查找本机 Python 3.11+ ..."
    PYTHON_BIN="$(find_python311 || true)"
    if [ -z "$PYTHON_BIN" ]; then
        echo "[ERROR] 未检测到 Python 3.11+（macOS 自带 python3 通常为 3.9，不支持本项目）。"
        echo "[HINT]  可任选其一解决："
        echo "        1) Homebrew 安装：brew install python@3.13"
        echo "        2) 免装 Python 一行运行：curl -fsSL https://raw.githubusercontent.com/wzm72/ai-year-in-review/main/scripts/run-macos.sh | sh"
        pause_on_error
        exit 1
    fi

    echo "[INFO] 使用 $PYTHON_BIN 创建虚拟环境 .venv ..."
    if ! "$PYTHON_BIN" -m venv "$SCRIPT_DIR/.venv"; then
        echo "[ERROR] 创建 .venv 失败。"
        pause_on_error
        exit 1
    fi

    echo "[INFO] 正在安装依赖 zstandard ..."
    if ! "$VENV_PY" -m pip install -q zstandard; then
        echo "[WARN] zstandard 安装失败（将跳过 Codex 的 .jsonl.zst 压缩历史），继续运行..."
    fi
fi

echo "[INFO] Running AI-Year-In-Review..."
"$VENV_PY" "$SCRIPT_DIR/run.py" "$@"
EXIT_CODE=$?

if [ "$EXIT_CODE" -ne 0 ]; then
    echo ""
    echo "[ERROR] Execution failed (exit code: $EXIT_CODE)."
    pause_on_error
    exit "$EXIT_CODE"
fi

exit 0
