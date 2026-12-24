# AI-Year-In-Review（AI 年度来信与票根生成器）

100% 本地只读、跨平台（Windows / macOS）的 AI 年度来信与高清「AI 票根」生成工具。无需 API Key、不调用大模型、零云端上传，本地汇总你一年用过的多款 AI 编程与对话工具记录，并支持 Windows + Mac 双机去重合并。

## 特性亮点

- **100% 本地只读与隐私安全**：绝不修改任何原始日志文件、绝不上传聊天原文；报告页面自带一键「隐藏金额与项目名」隐私开关，放心截图发朋友圈或博客。
- **开箱即用，零模型成本**：纯本地统计与内置中文书信模板拼装，支持 SQLite 文件级增量缓存（二次扫描不到 1 秒），离线 HTML 内置 Canvas 2x 高清票根 PNG 一键导出。
- **支持 14+ 主流 AI 工具（Windows / macOS 双端自动寻路）**：
  - **完整 Token 统计**：Codex（支持 `.jsonl` / `.jsonl.zst` 与多账号目录）、Antigravity（CLI / Desktop）、Claude Code（CLI / Desktop）、Qoder / Qoder CN、Cline。
  - **局部落盘 Token + 专属亮点**：Cursor（只读流式解析 `state.vscdb`、`workspaceStorage`、`agent-transcripts` 以及 `ai-code-tracking.db` 代码追踪指标）。
  - **仅计入会数与交互（本地无 Token 字段，报告透明标注）**：GitHub Copilot（VS Code `chatSessions` / Copilot CLI / JetBrains 活跃目录）、豆包 CLI（`doubao_cli` 轨迹）、Kiro（`.chat`）、Grok、Kimi、MiniMax、ZCode、TRAE。
  - **可选协作指标**：One 工作台任务、审查与交接计数。
- **Windows + macOS 双机合并**：两台电脑各生成一份不含聊天原文的 `snapshot-<year>-<host>.json`，通过 `--merge` 合并去重为一封完整全年来信。

## 快速开始

### 方式一：普通用户一键双击（推荐，免装 Python）

前往本仓库右侧 **Releases** 页面下载对应系统版本，运行后报告默认保存在 `下载/AI-Year-In-Review/` 目录并自动在浏览器打开：

- **Windows**：下载 `year-in-ai-windows-x64.exe` 直接双击运行。
  - *首次运行提示*：因未购买商业签名证书，若出现 Windows SmartScreen 蓝色提醒，点 **「更多信息」→「仍要运行」** 即可。
- **macOS（Apple Silicon）**：下载 `year-in-ai-macos-arm64.zip` 解压后，双击 `双击生成年度来信.command`。
  - *首次运行提示*：若提示“无法验证开发者”，请右键点击文件选择 **「打开」**，或在「系统设置 → 隐私与安全性」中点击 **「仍要打开」**。

### 方式二：开发者一行命令直接跑（免下载安装包、无系统弹窗）

如果本机已装 [`uv`](https://docs.astral.sh/uv/)（或 `pipx`），终端复制一行直接运行（把 `wzm72` 替换为你的 GitHub 用户名）：

```bash
# 使用 uvx 一行即跑（Windows / macOS 通用）
uvx --from git+https://github.com/wzm72/ai-year-in-review.git year-in-ai

# 或使用 pipx
pipx run --spec git+https://github.com/wzm72/ai-year-in-review.git year-in-ai
```

### 方式三：克隆源码本地运行（二次开发 / 自定义）

运行前提：Python 3.11+。

```bash
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install zstandard
.\.venv\Scripts\python.exe run.py

# macOS / Linux
python3 -m venv .venv
./.venv/bin/python -m pip install zstandard
./.venv/bin/python run.py
```

如需注册本地 `year-in-ai` 命令，可在虚拟环境内执行 `pip install -e .` 后直接运行 `year-in-ai`。

## 常用参数与双机合并

```bash
# 查看指定年份且不自动弹浏览器
python run.py --year 2026 --no-open

# 默认开启隐私脱敏（隐藏估算金额与真实项目名）
python run.py --privacy

# 忽略本地增量缓存，强制全量重新扫描
python run.py --no-cache

# Windows + macOS 双机合并
python run.py --merge snapshot-2026-WIN.json snapshot-2026-Mac.json --out output/merged
```

## 自定义开关与目录

编辑根目录（或可执行文件同级目录）下的 [sources.toml](sources.toml)：

- 在 `[sources]` 中按需开启或关闭某个 AI 工具。
- 在 `[custom_paths]` 中为非默认目录追加路径（支持 `~` 与环境变量）。

## 口径说明与边界

- **豆包普通聊天桌面版**：核心记录存于云端，本地无完整明文对话库，当前仅统计本地 `doubao_cli` 轨迹。
- **JetBrains / Android Studio Copilot**：采用 Nitrite/Xodus 专有二进制库，当前按会话目录修改时间统计活跃会数，未拆解内部消息与 Token。
- **Cursor Token 统计**：本地仅部分对话气泡落盘了 `tokenCount`，总额仅累加已记录 Token，绝不虚构估算。

## 本地打包构建（可选）

```bash
pip install -e ".[build]"
# Windows
pyinstaller --onefile --clean --name year-in-ai-windows-x64 --add-data "sources.toml;." --paths src run.py
# macOS
pyinstaller --onefile --clean --name year-in-ai --add-data "sources.toml:." --paths src run.py
```

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
