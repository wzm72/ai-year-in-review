"""命令行入口：支持单机只读扫描、自定义配置、缓存控制与 Windows/macOS 双机快照合并。"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

from .adapters import build_adapters
from .aggregator import aggregate_snapshots, build_machine_snapshot, load_snapshot, save_json
from .cache import ScanCache
from .html_report import render_html_report
from .letter import render_letter_markdown
from .paths import default_downloads_dir, expand_path, is_macos, is_windows, resolve_agent_roots


def _is_frozen() -> bool:
    """判断当前是否运行在 PyInstaller 打包后的独立可执行文件中。"""
    return bool(getattr(sys, "frozen", False))


def _default_config_path() -> Path:
    """按优先级查找 sources.toml：当前目录 > 可执行文件同级目录 > 打包内置 > 源码根目录。"""
    cwd_cfg = Path.cwd() / "sources.toml"
    if cwd_cfg.is_file():
        return cwd_cfg
    if _is_frozen():
        exe_cfg = Path(sys.executable).resolve().parent / "sources.toml"
        if exe_cfg.is_file():
            return exe_cfg
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            bundled = Path(meipass) / "sources.toml"
            if bundled.is_file():
                return bundled
    pkg_root = Path(__file__).resolve().parents[2]
    return pkg_root / "sources.toml"


def _resolve_output_and_cache(
    args_out: str,
    general: dict[str, Any],
    base_dir: Path,
    no_cache: bool,
    has_config_file: bool = True,
) -> tuple[Path, Path | None]:
    """解析输出目录与增量缓存路径；打包单文件或 uvx/PyPI 无配置运行时默认写入 ~/Downloads/AI-Year-In-Review。"""
    standalone_mode = _is_frozen() or not has_config_file
    if args_out:
        out_dir = expand_path(args_out) if Path(args_out).is_absolute() or args_out.startswith("~") else (Path.cwd() / args_out)
    elif standalone_mode:
        out_dir = default_downloads_dir() / "AI-Year-In-Review"
    else:
        raw_out = str(general.get("output_dir") or "output")
        out_dir = expand_path(raw_out) if Path(raw_out).is_absolute() or raw_out.startswith("~") else (base_dir / raw_out)

    if no_cache:
        return out_dir, None
    if standalone_mode:
        return out_dir, out_dir / "scan-cache.sqlite"
    raw_cache = str(general.get("cache_db") or "")
    if not raw_cache:
        return out_dir, None
    cache_path = expand_path(raw_cache) if Path(raw_cache).is_absolute() or raw_cache.startswith("~") else (base_dir / raw_cache)
    return out_dir, cache_path


def _load_config(cfg_path: Path) -> dict[str, Any]:
    if not cfg_path.is_file():
        return {}
    return tomllib.loads(cfg_path.read_text(encoding="utf-8"))


def _open_in_browser(path: Path) -> None:
    try:
        if is_windows():
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif is_macos():
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


def _write_outputs(
    report: dict[str, Any],
    out_dir: Path,
    year: int,
    privacy: bool,
    auto_open: bool,
    snapshot: dict[str, Any] | None = None,
) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    if snapshot is not None:
        host_slug = str(snapshot.get("machine", "local")).replace(" ", "_")
        snap_path = out_dir / f"snapshot-{year}-{host_slug}.json"
        save_json(snap_path, snapshot)
        paths["snapshot"] = snap_path

    report_json = out_dir / f"year-in-ai-{year}.json"
    save_json(report_json, report)
    paths["json"] = report_json

    md_path = out_dir / f"year-in-ai-{year}.md"
    md_path.write_text(render_letter_markdown(report, privacy=privacy), encoding="utf-8")
    paths["md"] = md_path

    html_path = out_dir / f"year-in-ai-{year}.html"
    html_path.write_text(render_html_report(report, default_privacy=privacy), encoding="utf-8")
    paths["html"] = html_path

    if auto_open:
        _open_in_browser(html_path)
    return paths


def main(argv: list[str] | None = None) -> int:
    """CLI 主函数：执行单机只读扫描或双机快照合并并输出 HTML / Markdown / JSON。"""
    parser = argparse.ArgumentParser(
        prog="year-in-ai",
        description="100% 本地只读 AI 年度来信与 AI 票根生成器（Windows / macOS，支持双机合并）",
    )
    parser.add_argument("--config", type=str, default="", help="sources.toml 配置文件路径")
    parser.add_argument("--year", type=int, default=0, help="统计目标年份（默认读取 sources.toml 或 2026）")
    parser.add_argument("--out", type=str, default="", help="报告输出目录（默认读取 sources.toml）")
    parser.add_argument("--no-cache", action="store_true", help="忽略 SQLite 增量缓存，全量重新扫描")
    parser.add_argument("--no-open", action="store_true", help="生成后不自动打开浏览器")
    parser.add_argument("--privacy", action="store_true", help="默认开启隐私脱敏（隐藏估算金额与真实项目名）")
    parser.add_argument(
        "--merge",
        nargs="+",
        metavar="SNAPSHOT_JSON",
        help="双机合并模式：传入多个 snapshot-*.json（如 Windows + macOS）合并生成统一报告",
    )
    args = parser.parse_args(argv)

    cfg_path = expand_path(args.config) if args.config else _default_config_path()
    cfg = _load_config(cfg_path)
    general = cfg.get("general") or {}
    sources_cfg: dict[str, bool] = cfg.get("sources") or {}
    custom_paths: dict[str, list[str]] = cfg.get("custom_paths") or {}

    year = args.year or int(general.get("year") or 2026)
    has_config_file = cfg_path.is_file()
    base_dir = cfg_path.parent if has_config_file else Path.cwd()
    out_dir, cache_path = _resolve_output_and_cache(
        args.out, general, base_dir, args.no_cache, has_config_file=has_config_file
    )
    auto_open = (not args.no_open) and bool(general.get("auto_open", True))

    # 双机合并模式
    if args.merge:
        snaps = [load_snapshot(expand_path(p)) for p in args.merge]
        report = aggregate_snapshots(snaps, year=year)
        paths = _write_outputs(report, out_dir, year, args.privacy, auto_open, snapshot=None)
        _print_summary(report, paths)
        return 0

    # 单机只读扫描模式
    cache = ScanCache(cache_path)
    adapters = build_adapters()
    outputs = []
    try:
        for name, adapter in adapters.items():
            if not sources_cfg.get(name, True):
                continue
            roots = resolve_agent_roots(name, custom_paths=custom_paths)
            if not roots:
                continue
            print(f"[scan] {adapter.label:<16} -> {len(roots)} dir(s)...", flush=True)
            out = adapter.scan(roots, year=year, cache=cache)
            if out.sessions or out.extras or out.notices:
                print(
                    f"       命中 {len(out.sessions)} 会话"
                    + (f", {len(out.extras)} 亮点指标" if out.extras else ""),
                    flush=True,
                )
            outputs.append(out)
        cache.commit()
    finally:
        cache.close()

    snapshot = build_machine_snapshot(year, outputs)
    report = aggregate_snapshots([snapshot], year=year)
    paths = _write_outputs(report, out_dir, year, args.privacy, auto_open, snapshot=snapshot)
    _print_summary(report, paths)
    return 0


def _print_summary(report: dict[str, Any], paths: dict[str, Path]) -> None:
    s = report["summary"]
    arch = report["archetype"]
    print("\n" + "=" * 54)
    print(f"AI 年度来信生成完成 ({report['year']}) | 印记：{arch['title']}")
    print(f"活跃：{s['active_days']} 天（最长连击 {s['longest_streak']} 天）| 工具：{s['total_agents']} 款")
    print(f"会话：{s['total_sessions']:,} 场 | 交互：{s['total_requests']:,} 轮")
    print(f"算力：{s['total_tokens_formatted']} Tokens | 缓存命中：{s['cache_hit_rate']}% | 估算费用：${s['estimated_cost_usd']:,.2f}")
    print("-" * 54)
    for ag in report["agents"]:
        tok = ag["tokens_formatted"] if ag["total_tokens"] > 0 else "—"
        print(f"  - {ag['label']:<15} {ag['sessions']:>4} 会话 | {ag['requests']:>6} 轮 | {ag['active_days']:>3} 天 | {tok} ({ag['token_coverage']})")
    print("-" * 54)
    for k, p in paths.items():
        print(f"  [{k:<8}] {p}")
    print("=" * 54)
