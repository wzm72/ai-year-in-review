#!/bin/sh
# macOS 一键引导运行脚本（curl -fsSL ... | sh）
# 说明：若本机未安装 uv，会自动将 Astral 官方 uv 安装至 ~/.local/bin，
# 并由 uvx 在用户目录自动缓存独立 Python 3.11+ 运行时与 ai-year-in-review 包（不改动系统 Python）。

set -eu

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

if ! command -v uvx >/dev/null 2>&1; then
    echo "[INFO] 未检测到 uv / uvx，正在安装官方 uv 至 ~/.local/bin ..."
    echo "[INFO] 首次运行还会自动下载并缓存独立 Python 3.11+ 运行时与 ai-year-in-review 包（位于 ~/.local/share/uv 与 ~/.cache/uv）。"
    if ! command -v curl >/dev/null 2>&1; then
        echo "[ERROR] 未找到 curl，无法自动安装 uv。" >&2
        exit 1
    fi
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi

if ! command -v uvx >/dev/null 2>&1; then
    echo "[ERROR] 安装后仍未找到 uvx，请重新打开终端或检查 ~/.local/bin 是否在 PATH 中。" >&2
    exit 1
fi

echo "[INFO] 正在启动 ai-year-in-review..."
exec uvx ai-year-in-review "$@"
