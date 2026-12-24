# AI-Year-In-Review（AI 年度来信与票根生成器）

100% 本地只读、跨平台（Windows / macOS）的 AI 年度来信与高清「AI 票根」生成工具。无需 API Key、不调用大模型、零云端上传，本地汇总你一年用过的多款 AI 编程与对话工具记录，并支持 Windows + Mac 双机去重合并。

## 特性亮点

- **100% 本地只读与隐私安全**：绝不修改任何原始日志文件、绝不上传聊天原文；报告页面自带一键「隐藏金额与项目名」隐私开关，放心截图发朋友圈或博客。
- **开箱即用，零模型成本**：纯本地统计与内置中文书信模板拼装，支持 SQLite 文件级增量缓存（二次扫描不到 1 秒），离线 HTML 内置 Canvas 2x 高清票根 PNG 一键导出。
- **支持 14+ 主流 AI 工具（Windows / macOS 双端自动寻路）**：
  - **完整 Token 统计**：Codex（支持 `.jsonl` / `.jsonl.zst` 与多账号目录）、Antigravity（CLI / Desktop）、Claude Code（CLI / Desktop）、Qoder / Qoder CN、Cline。
  - **局部落盘 Token + 专属亮点**：Cursor（只读流式解析 `state.vscdb`、`workspaceStorage`、`agent-transcripts` 以及 `ai-code-tracking.db` 代码追踪指标）。
  - **仅计入会数与交互（本地无 Token 字段，报告透明标注）**：GitHub Copilot（VS Code `chatSessions` / Copilot CLI / JetBrains 活跃目录）、豆包 CLI（`doubao_cli` 轨迹）、Kiro（`.chat`）、Grok、Kimi、MiniMax、ZCode、TRAE。
- **Windows + macOS 双机合并**：两台电脑各生成一份不含聊天原文的 `snapshot-<year>-<host>.json`，通过 `--merge` 合并去重为一封完整全年来信。

## 快速开始

### 方式一：一键双击（优先推荐，免装 Python）

- **Windows**：前往本仓库右侧 **Releases** 页面下载 `year-in-ai-windows-x64.exe` 直接双击运行；首次若出现 Windows SmartScreen 蓝色提醒（未购买商业签名证书），点 **「更多信息」→「仍要运行」** 即可。
- **macOS（Apple Silicon）**：前往 **Releases**（或手动触发本仓库 Actions 中的 **Build macOS Binary (Manual)** 工作流）下载 `year-in-ai-macos-arm64.zip`，解压后双击 `year-in-ai-macos-arm64.command` 运行。
  - *首次运行提示*：因未购买 Apple 开发者公证证书，macOS 首次拦截时请前往 **「系统设置」→「隐私与安全性」→「仍要打开」** 放行（或在终端执行 `xattr -dr com.apple.quarantine year-in-ai-macos-arm64.command` 后再双击）。

运行后报告默认保存在 `下载/AI-Year-In-Review/` 目录并自动在浏览器打开。

### 方式二：统一使用 `pip` 安装运行（PyPI 免打包、无系统未签名弹窗）

已发布至 [PyPI](https://pypi.org/project/ai-year-in-review/)，支持 Windows 与 macOS（Apple Silicon / Intel）。运行后报告默认保存在 `下载/AI-Year-In-Review/` 目录并自动在浏览器打开。

- **场景 A：本机已有 Python 3.11+ 与 `pip`（直接一行安装运行，推荐）**：

```bash
# Windows (PowerShell)：直接安装并运行（CMD 下可改为 python -m pip install -U ai-year-in-review && ai-year-in-review）
python -m pip install -U ai-year-in-review; if ($?) { ai-year-in-review }

# macOS / Linux：直接安装并运行
python3 -m pip install -U ai-year-in-review && ai-year-in-review

# macOS Homebrew Python 3.12+ 若遇 externally-managed-environment 报错，改用：
python3 -m pip install --break-system-packages -U ai-year-in-review && ai-year-in-review

# 国内网络直连 PyPI 慢或报 ReadTimeoutError 超时，追加清华镜像源秒装：
# Windows (PowerShell)
python -m pip install -U -i https://pypi.tuna.tsinghua.edu.cn/simple ai-year-in-review; if ($?) { ai-year-in-review }
# macOS / Linux
python3 -m pip install -U -i https://pypi.tuna.tsinghua.edu.cn/simple ai-year-in-review && ai-year-in-review
```

- **场景 B：不确定环境 / 缺 Python 或 `pip`（先自检补齐再运行，点右上角复制整段一起执行）**：

```powershell
# Windows (PowerShell)：整段复制粘贴回车即可
# 1. 检测 Python >= 3.11，不足则用 winget 安装 Python 3.13 并刷新当前窗口 PATH
if ((python -c "import sys;print(int(sys.version_info>=(3,11)))" 2>$null) -ne "1") { winget install -e --id Python.Python.3.13; $env:Path=[Environment]::GetEnvironmentVariable("Path","Machine")+";"+[Environment]::GetEnvironmentVariable("Path","User") }
# 2. 检测 pip（缺失则用 ensurepip 补齐），随后安装并运行 ai-year-in-review
if (!(python -m pip --version 2>$null)) { python -m ensurepip --upgrade }; python -m pip install -U ai-year-in-review; if ($?) { ai-year-in-review }
```

```bash
# macOS（终端）：整段复制粘贴回车即可
# 1. 检测 python3 >= 3.11，不足则通过 Homebrew 安装 python@3.13 并刷新当前 PATH
python3 -c 'import sys; raise SystemExit(sys.version_info<(3,11))' 2>/dev/null || { brew install python@3.13 && export PATH="/opt/homebrew/opt/python@3.13/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"; }
# 2. 检测 pip（缺失则补齐），安装 ai-year-in-review（遇 PEP 668 自动兜底）并运行
(python3 -m pip --version >/dev/null 2>&1 || python3 -m ensurepip --upgrade) && (python3 -m pip install -U ai-year-in-review || python3 -m pip install --break-system-packages -U ai-year-in-review) && ai-year-in-review
```

> **常见排错与兜底**：
> - 若安装成功但终端仍提示找不到 `ai-year-in-review`（Python `Scripts` 目录未入 PATH），可直接运行 `python -c "from year_in_ai.cli import main; raise SystemExit(main())"`（macOS 用 `python3`）。
> - 若 Windows 没有 `winget` 或 macOS 未装 Homebrew 且没有 Python 3.11+，请先前往 [python.org](https://www.python.org/downloads/) 安装 Python 3.13（Windows 记得勾选 **Add python.exe to PATH**），重开终端后再执行场景 A 即可。

- **一键卸载（用完即清，不影响系统 Python 与 `pip`）**：

```bash
# Windows
python -m pip uninstall -y ai-year-in-review

# macOS（若此前带 --break-system-packages 安装，请一并追加该参数）
python3 -m pip uninstall -y ai-year-in-review
```

### 方式三：克隆源码本地运行（二次开发 / 自定义）

运行前提：Python 3.11+。

- **一键运行脚本（推荐，自动创建/复用 `.venv` 并安装依赖）**：
  - **Windows**：双击根目录 `run.bat`（或终端执行 `.\run.bat`，支持透传 `--privacy` 等参数）。
  - **macOS**：访达双击根目录 `run.command`（或终端执行 `./run.command`；若直接下载源码 ZIP，请先执行一次 `chmod +x run.command`）。

- **手动命令运行**：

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
# 构建 Windows 单文件 exe
pyinstaller --onefile --clean --name year-in-ai-windows-x64 --add-data "sources.toml;." --paths src run.py
```

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
