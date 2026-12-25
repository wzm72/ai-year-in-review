"""自包含离线单页 HTML 报告生成器（信封展信 + 隐私脱敏切换 + Canvas 高清 AI 票根 PNG 导出）。"""

from __future__ import annotations

import html
import json
import re
from typing import Any

from .letter import LETTER_STYLES, render_letter_markdown, render_letter_paragraphs


# 11 套离线主题（保留原版「暖纸信笺」并新增 10 套浅色/暗色主题；与 4 套文风组成 44 种搭配）
THEMES: list[dict[str, str]] = [
    {
        "id": "classic",
        "name": "暖纸信笺",
        "bg": "#ece7dc",
        "bg_glow": "#f4efe4",
        "paper": "#faf7f0",
        "paper_edge": "#e4dccb",
        "surface": "#f3eee2",
        "chart_bg": "#f5f0e5",
        "bar_bg": "#e8e1d2",
        "tag_bg": "#eae3d5",
        "env_a": "#fbf8f1",
        "env_b": "#f0e8d8",
        "ink": "#1e2229",
        "ink_body": "#242933",
        "ink_strong": "#111418",
        "ink_soft": "#575d69",
        "seal": "#c84628",
        "seal_ink": "#ffffff",
        "seal_shadow": "rgba(200, 70, 40, 0.30)",
        "seal_tint": "rgba(200, 70, 40, 0.06)",
        "accent": "#0f766e",
        "accent_2": "#184e9e",
        "shadow": "0 18px 50px rgba(30, 34, 41, 0.10)",
        "line_soft": "rgba(0, 0, 0, 0.06)",
        "tear_line": "#cbc2ae",
        "receipt_bg": "#fffefb",
        "receipt_edge": "#dfd7c6",
        "receipt_dash": "#d2c8b4",
        "receipt_ink": "#191d24",
        "receipt_sub": "#666c78",
        "receipt_label": "#4b5563",
        "toast_bg": "#1e2229",
        "toast_ink": "#ffffff",
    },
    {
        "id": "midnight_terminal",
        "name": "深夜终端",
        "bg": "#0b1014",
        "bg_glow": "#132026",
        "paper": "#111920",
        "paper_edge": "#243440",
        "surface": "#16212a",
        "chart_bg": "#141f28",
        "bar_bg": "#21313c",
        "tag_bg": "#1c2d38",
        "env_a": "#16212b",
        "env_b": "#0d151b",
        "ink": "#e6f2ec",
        "ink_body": "#cddfd7",
        "ink_strong": "#f4fff9",
        "ink_soft": "#8aa39b",
        "seal": "#22c55e",
        "seal_ink": "#07140c",
        "seal_shadow": "rgba(34, 197, 94, 0.28)",
        "seal_tint": "rgba(34, 197, 94, 0.10)",
        "accent": "#10b981",
        "accent_2": "#38bdf8",
        "shadow": "0 20px 56px rgba(0, 0, 0, 0.45)",
        "line_soft": "rgba(255, 255, 255, 0.08)",
        "tear_line": "#2c414f",
        "receipt_bg": "#0e151b",
        "receipt_edge": "#263845",
        "receipt_dash": "#2e4656",
        "receipt_ink": "#e6f2ec",
        "receipt_sub": "#7d99a5",
        "receipt_label": "#9eb5be",
        "toast_bg": "#22c55e",
        "toast_ink": "#07140c",
    },
    {
        "id": "tokyo_night",
        "name": "东京夜幕",
        "bg": "#141625",
        "bg_glow": "#23284a",
        "paper": "#1b1f33",
        "paper_edge": "#313759",
        "surface": "#232842",
        "chart_bg": "#212640",
        "bar_bg": "#2f3557",
        "tag_bg": "#2b3152",
        "env_a": "#242945",
        "env_b": "#171a2d",
        "ink": "#e8ecff",
        "ink_body": "#cfd5f2",
        "ink_strong": "#ffffff",
        "ink_soft": "#929cc4",
        "seal": "#f7768e",
        "seal_ink": "#1a0b12",
        "seal_shadow": "rgba(247, 118, 142, 0.30)",
        "seal_tint": "rgba(247, 118, 142, 0.11)",
        "accent": "#7aa2f7",
        "accent_2": "#bb9af7",
        "shadow": "0 20px 56px rgba(5, 7, 18, 0.50)",
        "line_soft": "rgba(255, 255, 255, 0.08)",
        "tear_line": "#3d4570",
        "receipt_bg": "#161a2b",
        "receipt_edge": "#353c61",
        "receipt_dash": "#414a75",
        "receipt_ink": "#e8ecff",
        "receipt_sub": "#8b95bf",
        "receipt_label": "#adb6db",
        "toast_bg": "#7aa2f7",
        "toast_ink": "#0f1324",
    },
    {
        "id": "nordic_snow",
        "name": "北欧霜白",
        "bg": "#e6edf3",
        "bg_glow": "#f5f8fb",
        "paper": "#ffffff",
        "paper_edge": "#d5dfe8",
        "surface": "#f2f6fa",
        "chart_bg": "#f4f7fb",
        "bar_bg": "#dce5ee",
        "tag_bg": "#e6eef5",
        "env_a": "#fbfdff",
        "env_b": "#eaf1f7",
        "ink": "#1f2937",
        "ink_body": "#334155",
        "ink_strong": "#0f172a",
        "ink_soft": "#5c6b7c",
        "seal": "#2563eb",
        "seal_ink": "#ffffff",
        "seal_shadow": "rgba(37, 99, 235, 0.24)",
        "seal_tint": "rgba(37, 99, 235, 0.06)",
        "accent": "#0284c7",
        "accent_2": "#0d9488",
        "shadow": "0 18px 48px rgba(15, 23, 42, 0.08)",
        "line_soft": "rgba(15, 23, 42, 0.06)",
        "tear_line": "#c2cfdc",
        "receipt_bg": "#fcfdff",
        "receipt_edge": "#d2dde7",
        "receipt_dash": "#c3d0dc",
        "receipt_ink": "#17202e",
        "receipt_sub": "#64748b",
        "receipt_label": "#475569",
        "toast_bg": "#0f172a",
        "toast_ink": "#ffffff",
    },
    {
        "id": "matcha_journal",
        "name": "抹茶手账",
        "bg": "#e4ebd8",
        "bg_glow": "#f2f5ea",
        "paper": "#fafcf6",
        "paper_edge": "#d4dec4",
        "surface": "#eff4e6",
        "chart_bg": "#f2f6ea",
        "bar_bg": "#dae3cc",
        "tag_bg": "#e2ead4",
        "env_a": "#f8fbf3",
        "env_b": "#e8efdc",
        "ink": "#212e21",
        "ink_body": "#2e3c2e",
        "ink_strong": "#141f14",
        "ink_soft": "#5b6d58",
        "seal": "#4d7c3f",
        "seal_ink": "#ffffff",
        "seal_shadow": "rgba(77, 124, 63, 0.26)",
        "seal_tint": "rgba(77, 124, 63, 0.08)",
        "accent": "#65a30d",
        "accent_2": "#8b5e34",
        "shadow": "0 18px 48px rgba(33, 46, 33, 0.09)",
        "line_soft": "rgba(33, 46, 33, 0.07)",
        "tear_line": "#bfcca9",
        "receipt_bg": "#fcfef9",
        "receipt_edge": "#cfd9be",
        "receipt_dash": "#bdcaaa",
        "receipt_ink": "#1d291d",
        "receipt_sub": "#62735f",
        "receipt_label": "#435441",
        "toast_bg": "#2b3d28",
        "toast_ink": "#f4f8ee",
    },
    {
        "id": "sakura_dusk",
        "name": "樱雾晚霞",
        "bg": "#f3e4e7",
        "bg_glow": "#fbf2f4",
        "paper": "#fff9fa",
        "paper_edge": "#e9d2d8",
        "surface": "#f9eef1",
        "chart_bg": "#faf1f3",
        "bar_bg": "#ecdbe0",
        "tag_bg": "#f1dfe4",
        "env_a": "#fff8fa",
        "env_b": "#f5e3e8",
        "ink": "#2e1f27",
        "ink_body": "#3d2a34",
        "ink_strong": "#1f1219",
        "ink_soft": "#755b66",
        "seal": "#be3455",
        "seal_ink": "#ffffff",
        "seal_shadow": "rgba(190, 52, 85, 0.26)",
        "seal_tint": "rgba(190, 52, 85, 0.07)",
        "accent": "#db2777",
        "accent_2": "#7c3aed",
        "shadow": "0 18px 48px rgba(61, 30, 45, 0.09)",
        "line_soft": "rgba(46, 31, 39, 0.06)",
        "tear_line": "#d9bac3",
        "receipt_bg": "#fffbfc",
        "receipt_edge": "#e6cdd4",
        "receipt_dash": "#d8bac2",
        "receipt_ink": "#2a1b23",
        "receipt_sub": "#7a606c",
        "receipt_label": "#59404b",
        "toast_bg": "#3c1f2e",
        "toast_ink": "#fff5f7",
    },
    {
        "id": "ocean_blueprint",
        "name": "海盐蓝图",
        "bg": "#dde9f2",
        "bg_glow": "#eef5fa",
        "paper": "#f9fcff",
        "paper_edge": "#c3d6e6",
        "surface": "#ebf3f9",
        "chart_bg": "#eef5fa",
        "bar_bg": "#cfe0ed",
        "tag_bg": "#d8e7f3",
        "env_a": "#f6fbff",
        "env_b": "#e1edf7",
        "ink": "#152b40",
        "ink_body": "#1f3a52",
        "ink_strong": "#0d1f30",
        "ink_soft": "#4e6a82",
        "seal": "#c2410c",
        "seal_ink": "#ffffff",
        "seal_shadow": "rgba(194, 65, 12, 0.28)",
        "seal_tint": "rgba(194, 65, 12, 0.07)",
        "accent": "#0369a1",
        "accent_2": "#0e7490",
        "shadow": "0 18px 48px rgba(15, 43, 68, 0.10)",
        "line_soft": "rgba(21, 43, 64, 0.07)",
        "tear_line": "#aec7db",
        "receipt_bg": "#fcfeff",
        "receipt_edge": "#bed2e2",
        "receipt_dash": "#adc4d6",
        "receipt_ink": "#132638",
        "receipt_sub": "#547088",
        "receipt_label": "#345068",
        "toast_bg": "#152b40",
        "toast_ink": "#f2f8fd",
    },
    {
        "id": "espresso_club",
        "name": "浓缩咖啡",
        "bg": "#18120e",
        "bg_glow": "#2c2018",
        "paper": "#221a14",
        "paper_edge": "#3d2f24",
        "surface": "#2b2119",
        "chart_bg": "#281f17",
        "bar_bg": "#3c2e23",
        "tag_bg": "#36291f",
        "env_a": "#2d2219",
        "env_b": "#1c1510",
        "ink": "#f3e8dc",
        "ink_body": "#dfd0be",
        "ink_strong": "#fff7ee",
        "ink_soft": "#a9927c",
        "seal": "#d9924c",
        "seal_ink": "#1d1208",
        "seal_shadow": "rgba(217, 146, 76, 0.28)",
        "seal_tint": "rgba(217, 146, 76, 0.11)",
        "accent": "#c08457",
        "accent_2": "#e3b261",
        "shadow": "0 20px 56px rgba(0, 0, 0, 0.48)",
        "line_soft": "rgba(255, 240, 220, 0.08)",
        "tear_line": "#4d3b2d",
        "receipt_bg": "#1d1611",
        "receipt_edge": "#433428",
        "receipt_dash": "#524032",
        "receipt_ink": "#f3e8dc",
        "receipt_sub": "#a48e78",
        "receipt_label": "#c7b19a",
        "toast_bg": "#d9924c",
        "toast_ink": "#1d1208",
    },
    {
        "id": "bauhaus_press",
        "name": "包豪斯刊",
        "bg": "#ededeb",
        "bg_glow": "#f7f7f5",
        "paper": "#ffffff",
        "paper_edge": "#1f1f1f",
        "surface": "#f5f5f2",
        "chart_bg": "#f5f5f2",
        "bar_bg": "#dcdcd6",
        "tag_bg": "#e7e7e2",
        "env_a": "#ffffff",
        "env_b": "#efefea",
        "ink": "#141414",
        "ink_body": "#242424",
        "ink_strong": "#000000",
        "ink_soft": "#575752",
        "seal": "#d62828",
        "seal_ink": "#ffffff",
        "seal_shadow": "rgba(214, 40, 40, 0.24)",
        "seal_tint": "rgba(214, 40, 40, 0.06)",
        "accent": "#1d4ed8",
        "accent_2": "#141414",
        "shadow": "0 12px 0 rgba(20, 20, 20, 0.08)",
        "line_soft": "rgba(20, 20, 20, 0.10)",
        "tear_line": "#4a4a46",
        "receipt_bg": "#ffffff",
        "receipt_edge": "#1f1f1f",
        "receipt_dash": "#8c8c84",
        "receipt_ink": "#111111",
        "receipt_sub": "#595954",
        "receipt_label": "#333330",
        "toast_bg": "#141414",
        "toast_ink": "#ffffff",
    },
    {
        "id": "solarized_archive",
        "name": "胶片档案",
        "bg": "#eee8d5",
        "bg_glow": "#f8f2e2",
        "paper": "#fdf6e3",
        "paper_edge": "#ddd2b4",
        "surface": "#f2ebd4",
        "chart_bg": "#f5eed9",
        "bar_bg": "#e2d8bd",
        "tag_bg": "#e6dcbf",
        "env_a": "#fdf7e6",
        "env_b": "#ede3c7",
        "ink": "#2d3b42",
        "ink_body": "#3d4d54",
        "ink_strong": "#17262d",
        "ink_soft": "#53676e",
        "seal": "#b54012",
        "seal_ink": "#ffffff",
        "seal_shadow": "rgba(181, 64, 18, 0.28)",
        "seal_tint": "rgba(181, 64, 18, 0.07)",
        "accent": "#2aa198",
        "accent_2": "#268bd2",
        "shadow": "0 18px 48px rgba(45, 59, 66, 0.10)",
        "line_soft": "rgba(45, 59, 66, 0.08)",
        "tear_line": "#c5b999",
        "receipt_bg": "#fef9ec",
        "receipt_edge": "#d8cca9",
        "receipt_dash": "#c7ba94",
        "receipt_ink": "#24333a",
        "receipt_sub": "#657b83",
        "receipt_label": "#4a5e66",
        "toast_bg": "#073642",
        "toast_ink": "#fdf6e3",
    },
    {
        "id": "aurora_glass",
        "name": "极光青黛",
        "bg": "#0c181d",
        "bg_glow": "#14303a",
        "paper": "#12232b",
        "paper_edge": "#244452",
        "surface": "#182e38",
        "chart_bg": "#152a33",
        "bar_bg": "#213f4c",
        "tag_bg": "#1d3844",
        "env_a": "#172f3a",
        "env_b": "#0d1b21",
        "ink": "#e4f6f7",
        "ink_body": "#c8e4e6",
        "ink_strong": "#f5ffff",
        "ink_soft": "#85afb4",
        "seal": "#2dd4bf",
        "seal_ink": "#071d1b",
        "seal_shadow": "rgba(45, 212, 191, 0.28)",
        "seal_tint": "rgba(45, 212, 191, 0.10)",
        "accent": "#06b6d4",
        "accent_2": "#34d399",
        "shadow": "0 20px 56px rgba(0, 0, 0, 0.46)",
        "line_soft": "rgba(220, 250, 255, 0.08)",
        "tear_line": "#2c5463",
        "receipt_bg": "#0f1e25",
        "receipt_edge": "#264857",
        "receipt_dash": "#305a6b",
        "receipt_ink": "#e4f6f7",
        "receipt_sub": "#7ea8ae",
        "receipt_label": "#a2c5ca",
        "toast_bg": "#2dd4bf",
        "toast_ink": "#071d1b",
    },
]


def _md_bold_to_html(text: str) -> str:
    escaped = html.escape(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)


def render_html_report(report: dict[str, Any], default_privacy: bool = False) -> str:
    """生成 100% 离线单文件 HTML（零外链依赖，Windows / macOS 浏览器均可直接打开与导出 PNG）。"""
    year = report["year"]
    arch = report["archetype"]
    styles_payload: list[dict[str, Any]] = []
    for st in LETTER_STYLES:
        sid = st["id"]
        styles_payload.append({
            "id": sid,
            "name": st["name"],
            "bodyClass": st["body_class"],
            "envelopeEyebrow": st["envelope_eyebrow"].format(year=year),
            "envelopeTitle": st["envelope_title"].format(year=year),
            "envelopeSub": st["envelope_sub"].format(year=year),
            "openBtn": st["open_btn"].format(year=year),
            "letterTitle": st["letter_title"].format(year=year),
            "parasFull": [_md_bold_to_html(p) for p in render_letter_paragraphs(report, privacy=False, style=sid)],
            "parasPriv": [_md_bold_to_html(p) for p in render_letter_paragraphs(report, privacy=True, style=sid)],
            "mdFull": render_letter_markdown(report, privacy=False, style=sid),
            "mdPriv": render_letter_markdown(report, privacy=True, style=sid),
        })

    payload = {
        "report": report,
        "styles": styles_payload,
        "defaultPrivacy": default_privacy,
        "themes": THEMES,
    }
    style_options_html = "\n        ".join(
        f'<option value="{html.escape(st["id"])}">文风：{html.escape(st["name"])}</option>'
        for st in LETTER_STYLES
    )
    theme_options_html = "\n        ".join(
        f'<option value="{html.escape(t["id"])}">配色：{html.escape(t["name"])}</option>'
        for t in THEMES
    )
    # 防止 </script> 意外截断内联脚本
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>致 {year} 年的你 · AI 年度来信与票根</title>
<style>
  :root {{
    --bg: #ece7dc;
    --bg-glow: #f4efe4;
    --paper: #faf7f0;
    --paper-edge: #e4dccb;
    --surface: #f3eee2;
    --chart-bg: #f5f0e5;
    --bar-bg: #e8e1d2;
    --tag-bg: #eae3d5;
    --env-a: #fbf8f1;
    --env-b: #f0e8d8;
    --ink: #1e2229;
    --ink-body: #242933;
    --ink-strong: #111418;
    --ink-soft: #575d69;
    --seal: #c84628;
    --seal-ink: #ffffff;
    --seal-shadow: rgba(200, 70, 40, 0.30);
    --seal-tint: rgba(200, 70, 40, 0.06);
    --accent: #0f766e;
    --accent-2: #184e9e;
    --shadow: 0 18px 50px rgba(30, 34, 41, 0.10);
    --line-soft: rgba(0, 0, 0, 0.06);
    --tear-line: #cbc2ae;
    --receipt-bg: #fffefb;
    --receipt-edge: #dfd7c6;
    --receipt-dash: #d2c8b4;
    --receipt-ink: #191d24;
    --receipt-sub: #666c78;
    --receipt-label: #4b5563;
    --toast-bg: #1e2229;
    --toast-ink: #ffffff;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    min-height: 100vh;
    background: radial-gradient(circle at top, var(--bg-glow) 0%, var(--bg) 68%);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei UI", "Segoe UI", sans-serif;
    line-height: 1.75;
    padding: 24px 16px 64px;
    transition: background .25s ease, color .25s ease;
  }}
  .wrap {{ max-width: 820px; margin: 0 auto; }}
  .topbar {{
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between;
    margin-bottom: 18px;
  }}
  .topbar-left {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
  .brand {{ font-size: 13px; letter-spacing: 0.14em; color: var(--ink-soft); font-weight: 700; text-transform: uppercase; }}
  #btnResetDefault {{
    background: #f7f1e3; border: 1.5px solid #b8472e; color: #9e351e;
    font-weight: 700; padding: 6px 12px; font-size: 12px;
    box-shadow: 0 2px 8px rgba(38, 24, 14, 0.10);
  }}
  #btnResetDefault:hover {{ background: #fff6ea; border-color: #9e351e; color: #7f2814; }}
  .actions {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  button, select.theme-select {{
    border: 1px solid var(--paper-edge); background: var(--paper); color: var(--ink);
    padding: 8px 14px; border-radius: 999px; cursor: pointer; font-size: 13px; font-weight: 600;
    transition: all .15s ease;
  }}
  select.theme-select {{
    -webkit-appearance: none; appearance: none; outline: none;
    padding-right: 32px;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12' fill='none'%3E%3Cpath d='M2.5 4.25L6 7.75L9.5 4.25' stroke='%23fffaf2' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-position: right 12px center;
    background-size: 12px 12px;
  }}
  select.theme-select option {{
    background: #fffdf9; color: #241f1a;
  }}
  /* 东方印泥 / 矿彩文具色系：与年度信笺画风和谐，同时在浅色/暗色主题下都清晰醒目 */
  #styleSelect {{
    background-color: #a84f10; border-color: #8c3f0b; color: #fffaf2;
    font-weight: 700; box-shadow: 0 3px 10px rgba(168, 79, 16, 0.26);
  }}
  #styleSelect:hover {{ background-color: #93430c; border-color: #783508; }}
  #themeSelect {{
    background-color: #1d6f6a; border-color: #165955; color: #f6fffd;
    font-weight: 700; box-shadow: 0 3px 10px rgba(29, 111, 106, 0.26);
  }}
  #themeSelect:hover {{ background-color: #175c58; border-color: #114744; }}
  #btnRandomAll {{
    background-color: #7a3f68; border-color: #633154; color: #fff8fc;
    font-weight: 700; box-shadow: 0 3px 10px rgba(122, 63, 104, 0.26);
  }}
  #btnRandomAll:hover {{ background-color: #683458; border-color: #522845; }}
  button:hover, select.theme-select:hover {{ transform: translateY(-1px); box-shadow: 0 4px 12px var(--line-soft); }}
  button.primary {{ background: var(--seal); color: var(--seal-ink); border-color: var(--seal); }}
  button.active {{ background: var(--ink); color: var(--paper); border-color: var(--ink); }}
  .envelope {{
    background: linear-gradient(145deg, var(--env-a), var(--env-b));
    border: 1px solid var(--paper-edge); border-radius: 18px; padding: 38px 28px;
    text-align: center; box-shadow: var(--shadow); margin-bottom: 24px;
  }}
  .envelope .eyebrow {{ font-size: 12px; letter-spacing: .2em; color: var(--seal); font-weight: 700; }}
  .envelope h1 {{ margin: 10px 0 8px; font-size: 28px; letter-spacing: 0.02em; }}
  .envelope p {{ margin: 0 0 22px; color: var(--ink-soft); font-size: 14px; }}
  .wax {{
    display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    background: var(--seal); color: var(--seal-ink); border: none; border-radius: 999px;
    padding: 12px 26px; font-size: 15px; font-weight: 700; box-shadow: 0 8px 20px var(--seal-shadow);
  }}
  .letter-shell {{
    background: var(--paper); border: 1px solid var(--paper-edge); border-radius: 18px;
    padding: 36px 34px; box-shadow: var(--shadow); position: relative; overflow: hidden;
  }}
  .letter-header {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 16px;
    border-bottom: 1px dashed var(--paper-edge); padding-bottom: 20px; margin-bottom: 24px;
  }}
  .letter-title {{ margin: 0; font-size: 26px; font-family: Georgia, "Songti SC", "SimSun", serif; }}
  .letter-meta {{ font-size: 12px; color: var(--ink-soft); margin-top: 6px; }}
  .seal-badge {{
    border: 2px solid var(--seal); color: var(--seal); border-radius: 12px;
    padding: 6px 14px; text-align: center; transform: rotate(-2deg);
    background: var(--seal-tint);
  }}
  .seal-badge .cn {{ font-size: 16px; font-weight: 800; letter-spacing: .1em; }}
  .seal-badge .en {{ font-size: 10px; letter-spacing: .12em; opacity: .8; }}
  .letter-body p {{
    margin: 0 0 16px; font-size: 15.5px; color: var(--ink-body);
    font-family: Georgia, "PingFang SC", "Microsoft YaHei UI", serif;
  }}
  .letter-body strong {{ color: var(--ink-strong); }}
  /* 文风 2：幽默吐槽（轻快卡片 + 引号开篇） */
  .letter-body.style-humor p {{
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei UI", sans-serif;
    font-size: 15px; line-height: 1.72;
    background: var(--surface); border: 1px dashed var(--paper-edge);
    padding: 12px 16px; border-radius: 12px; margin-bottom: 12px;
  }}
  .letter-body.style-humor p:first-child {{
    position: relative; padding-left: 38px;
  }}
  .letter-body.style-humor p:first-child::before {{
    content: "“"; position: absolute; left: 12px; top: -4px;
    font-size: 40px; line-height: 1.1; color: var(--seal); font-family: Georgia, serif; opacity: .75;
  }}
  /* 文风 3：犀利锐评（报刊社论强调） */
  .letter-body.style-roast p {{
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei UI", sans-serif;
    font-size: 15px; line-height: 1.75;
    border-bottom: 1px solid var(--line-soft); padding: 0 0 12px; margin-bottom: 12px;
  }}
  .letter-body.style-roast p:last-child {{
    border-bottom: none; background: var(--seal-tint);
    border-left: 4px solid var(--seal); padding: 12px 16px; border-radius: 8px;
  }}
  /* 文风 4：杂志诗笺（居中宽行距留白） */
  .letter-body.style-poetic {{
    text-align: center; padding: 14px 18px;
    border-top: 1px solid var(--paper-edge); border-bottom: 1px solid var(--paper-edge);
  }}
  .letter-body.style-poetic p {{
    max-width: 560px; margin: 0 auto 20px;
    font-family: Georgia, "Songti SC", "STSong", "PingFang SC", serif;
    font-size: 16px; line-height: 2.05; letter-spacing: 0.03em;
  }}
  .letter-body.style-poetic p:last-child {{ margin-bottom: 4px; }}
  .grid-kpi {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px; margin: 26px 0;
  }}
  .kpi {{
    background: var(--surface); border: 1px solid var(--paper-edge); border-radius: 12px; padding: 14px 16px;
  }}
  .kpi .label {{ font-size: 12px; color: var(--ink-soft); }}
  .kpi .val {{ font-size: 22px; font-weight: 800; margin-top: 4px; color: var(--ink); }}
  .kpi .sub {{ font-size: 11px; color: var(--ink-soft); margin-top: 2px; }}
  h2.sec {{
    font-size: 15px; letter-spacing: .06em; margin: 28px 0 12px;
    padding-left: 10px; border-left: 3px solid var(--seal);
  }}
  .agent-row {{
    display: grid; grid-template-columns: 140px 1fr auto; gap: 12px; align-items: center;
    padding: 8px 0; border-bottom: 1px solid var(--line-soft); font-size: 13px;
  }}
  .bar-bg {{ height: 9px; background: var(--bar-bg); border-radius: 99px; overflow: hidden; }}
  .bar-fill {{ height: 100%; background: linear-gradient(90deg, var(--accent), var(--accent-2)); border-radius: 99px; }}
  .tag {{
    display: inline-block; font-size: 11px; padding: 1px 7px; border-radius: 99px;
    background: var(--tag-bg); color: var(--ink-soft); margin-left: 6px;
  }}
  .charts-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 18px; margin-top: 12px; }}
  .chart-card {{ background: var(--chart-bg); border: 1px solid var(--paper-edge); border-radius: 12px; padding: 14px; }}
  .chart-card h3 {{ margin: 0 0 10px; font-size: 13px; color: var(--ink-soft); }}
  .mini-bars {{ display: flex; align-items: flex-end; gap: 3px; height: 78px; padding-top: 8px; }}
  .mini-bars .col {{ flex: 1; display: flex; flex-direction: column; align-items: center; height: 100%; justify-content: flex-end; }}
  .mini-bars .fill {{ width: 100%; background: var(--accent-2); border-radius: 3px 3px 0 0; min-height: 2px; opacity: .86; }}
  .mini-bars .fill.night {{ background: var(--seal); }}
  .mini-bars .lbl {{ font-size: 9px; color: var(--ink-soft); margin-top: 4px; }}
  .pills {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }}
  .pill {{ background: var(--surface); border: 1px solid var(--paper-edge); border-radius: 10px; padding: 8px 12px; font-size: 13px; }}
  .footnote {{
    margin-top: 22px; padding-top: 14px; border-top: 1px solid var(--line-soft);
    font-size: 12px; color: var(--ink-soft);
  }}
  .tear {{
    text-align: center; margin: 28px 0 22px; font-size: 12px; color: var(--ink-soft);
    letter-spacing: .16em; position: relative;
  }}
  .tear::before {{
    content: ""; position: absolute; left: 0; right: 0; top: 50%;
    border-top: 2px dashed var(--tear-line); z-index: 0;
  }}
  .tear span {{ background: var(--bg); padding: 0 14px; position: relative; z-index: 1; }}
  .receipt-wrap {{ display: flex; flex-direction: column; align-items: center; gap: 14px; }}
  .receipt-card {{
    width: 100%; max-width: 440px; background: var(--receipt-bg); color: var(--receipt-ink);
    border: 1px solid var(--receipt-edge); border-radius: 14px; padding: 26px 24px;
    box-shadow: var(--shadow);
    font-family: "SFMono-Regular", Consolas, "Liberation Mono", "Microsoft YaHei UI", monospace;
    position: relative;
  }}
  .r-head {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 1px dashed var(--receipt-dash); padding-bottom: 12px; }}
  .r-title {{ font-weight: 800; font-size: 15px; letter-spacing: .08em; }}
  .r-sub {{ font-size: 11px; color: var(--receipt-sub); }}
  .r-line {{ display: flex; justify-content: space-between; font-size: 12.5px; padding: 5px 0; }}
  .r-sep {{ border-top: 1px dashed var(--receipt-dash); margin: 10px 0; }}
  .r-stamp {{
    position: absolute; right: 20px; bottom: 54px; width: 92px; height: 92px; border-radius: 50%;
    border: 2.5px solid var(--seal); color: var(--seal);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    transform: rotate(-14deg); pointer-events: none; background: var(--seal-tint);
  }}
  .r-stamp .st-top {{ font-size: 9px; letter-spacing: .1em; }}
  .r-stamp .st-mid {{ font-size: 14px; font-weight: 800; margin: 2px 0; }}
  .r-foot {{ text-align: center; font-size: 10.5px; color: var(--receipt-sub); margin-top: 12px; letter-spacing: .08em; }}
  .toast {{
    position: fixed; bottom: 22px; left: 50%; transform: translateX(-50%);
    background: var(--toast-bg); color: var(--toast-ink); padding: 10px 18px; border-radius: 999px;
    font-size: 13px; opacity: 0; pointer-events: none; transition: opacity .2s;
    z-index: 99;
  }}
  .toast.show {{ opacity: 1; }}
  .hidden {{ display: none; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="topbar">
    <div class="topbar-left">
      <button id="btnResetDefault" title="恢复最初默认文风（温情书信）与默认配色（暖纸信笺）">恢复默认</button>
      <div class="brand">YEAR IN AI · {year} · 100% LOCAL READ-ONLY</div>
    </div>
    <div class="actions">
      <select id="styleSelect" class="theme-select" aria-label="切换文风">
        {style_options_html}
      </select>
      <select id="themeSelect" class="theme-select" aria-label="切换配色主题">
        {theme_options_html}
      </select>
      <button id="btnRandomAll" title="随机切换文风与配色">随机搭配</button>
      <button id="btnPrivacy">隐藏金额与项目名</button>
      <button id="btnCopy">复制来信全文</button>
      <button id="btnPng" class="primary">保存高清 AI 票根 PNG ↓</button>
    </div>
  </div>

  <div id="envelope" class="envelope">
    <div class="eyebrow" id="envEyebrow">YEAR IN AI · {year}</div>
    <h1 id="envTitle">致 {year} 年的你：一封来自本地档案室的年度来信</h1>
    <p id="envSub">100% 本地只读汇总 · 零云端上传 · 附可保存高清 AI 票根</p>
    <button id="btnOpen" class="wax">火漆启封 · 展信阅读</button>
  </div>

  <div id="content" class="hidden">
    <article class="letter-shell">
      <div class="letter-header">
        <div>
          <h1 class="letter-title" id="letterTitle">致 {year} 年的你 · AI 年度来信</h1>
          <div class="letter-meta" id="metaLine"></div>
        </div>
        <div class="seal-badge">
          <div class="cn">{html.escape(arch['title'])}</div>
          <div class="en">{html.escape(arch['en'])}</div>
        </div>
      </div>

      <div class="letter-body" id="letterBody"></div>
      <div class="grid-kpi" id="kpiGrid"></div>

      <h2 class="sec">各 AI 工具协作分布</h2>
      <div id="agentList"></div>

      <div class="charts-2">
        <div class="chart-card">
          <h3>24 小时作息分布（红柱为 23:00–04:59 深夜时段）</h3>
          <div class="mini-bars" id="hourChart"></div>
        </div>
        <div class="chart-card">
          <h3>{year} 年月度活跃节奏</h3>
          <div class="mini-bars" id="monthChart"></div>
        </div>
      </div>

      <h2 class="sec">高频项目与亮点侧影</h2>
      <div class="pills" id="projectPills"></div>
      <div class="pills" id="extraPills"></div>

      <div class="footnote" id="footnote"></div>
    </article>

    <div class="tear"><span>✂ 撕下票根，留作纪念</span></div>

    <div class="receipt-wrap">
      <div class="receipt-card" id="receiptCard"></div>
      <button id="btnPng2" class="primary">导出 2x 高清票根 PNG ↓</button>
    </div>
  </div>
</div>

<div id="toast" class="toast"></div>
<canvas id="receiptCanvas" class="hidden"></canvas>

<script>
const DATA = {payload_json};
const THEMES = DATA.themes || [];
const STYLES = DATA.styles || [];
const THEME_STORAGE_KEY = 'year-in-ai-last-theme';
const STYLE_STORAGE_KEY = 'year-in-ai-last-style';
let privacyMode = Boolean(DATA.defaultPrivacy);
let currentTheme = THEMES[0];
let currentStyle = STYLES[0];
const R = DATA.report;
const S = R.summary;

function pickRandom(list, excludeId) {{
  if (list.length <= 1) return list[0];
  const pool = excludeId ? list.filter(x => x.id !== excludeId) : list;
  return pool[Math.floor(Math.random() * pool.length)];
}}

function applyTheme(themeId, notify) {{
  const found = THEMES.find(t => t.id === themeId) || THEMES[0];
  currentTheme = found;
  const root = document.documentElement.style;
  for (const [k, v] of Object.entries(found)) {{
    if (k === 'id' || k === 'name') continue;
    root.setProperty('--' + k.replace(/_/g, '-'), v);
  }}
  const sel = document.getElementById('themeSelect');
  if (sel && sel.value !== found.id) sel.value = found.id;
  try {{ localStorage.setItem(THEME_STORAGE_KEY, found.id); }} catch (_e) {{}}
  if (notify) showToast(`已切换配色：${{found.name}}`);
}}

function applyStyle(styleId, notify) {{
  const found = STYLES.find(s => s.id === styleId) || STYLES[0];
  currentStyle = found;
  const sel = document.getElementById('styleSelect');
  if (sel && sel.value !== found.id) sel.value = found.id;
  try {{ localStorage.setItem(STYLE_STORAGE_KEY, found.id); }} catch (_e) {{}}
  renderAll();
  if (notify) showToast(`已切换文风：${{found.name}}`);
}}

function initRandomLook() {{
  let lastTheme = '';
  let lastStyle = '';
  try {{
    lastTheme = localStorage.getItem(THEME_STORAGE_KEY) || '';
    lastStyle = localStorage.getItem(STYLE_STORAGE_KEY) || '';
  }} catch (_e) {{}}
  applyTheme(pickRandom(THEMES, lastTheme).id, false);
  applyStyle(pickRandom(STYLES, lastStyle).id, false);
}}

function showToast(msg) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.remove('show'), 2600);
}}

function covText(cov) {{
  if (cov === 'full') return '完整 Token';
  if (cov === 'partial') return '局部 Token';
  return '仅会话';
}}

function renderAll() {{
  document.getElementById('metaLine').textContent =
    `设备：${{R.machines.join(' + ')}} ｜ 生成时间：${{R.generated_at}}`;

  const btnP = document.getElementById('btnPrivacy');
  btnP.textContent = privacyMode ? '已隐藏金额与项目名' : '隐藏金额与项目名';
  btnP.classList.toggle('active', privacyMode);

  // 0. 信封与信件标题（跟随当前文风）
  document.getElementById('envEyebrow').textContent = currentStyle.envelopeEyebrow;
  document.getElementById('envTitle').textContent = currentStyle.envelopeTitle;
  document.getElementById('envSub').textContent = currentStyle.envelopeSub;
  document.getElementById('btnOpen').textContent = currentStyle.openBtn;
  document.getElementById('letterTitle').textContent = currentStyle.letterTitle;

  // 1. 正文
  const paras = privacyMode ? currentStyle.parasPriv : currentStyle.parasFull;
  const bodyEl = document.getElementById('letterBody');
  bodyEl.className = `letter-body ${{currentStyle.bodyClass}}`;
  bodyEl.innerHTML = paras.map(p => `<p>${{p}}</p>`).join('');

  // 2. KPI 卡片
  const kpis = [
    {{ label: '全年活跃天数', val: `${{S.active_days}} 天`, sub: `最长连续 ${{S.longest_streak}} 天 · 留白 ${{S.rest_days}} 天` }},
    {{ label: 'AI 协作总量', val: `${{S.total_sessions.toLocaleString()}} 场`, sub: `${{S.total_requests.toLocaleString()}} 轮交互 · ${{S.total_agents}} 款工具` }},
    {{ label: '已记录算力', val: S.total_tokens_formatted, sub: `缓存命中率 ${{S.cache_hit_rate}}%` }},
    {{ label: '参考估算费用', val: privacyMode ? '••••' : `$${{S.estimated_cost_usd.toLocaleString()}}`, sub: privacyMode ? '隐私模式已隐藏' : '按公开单价估算' }},
  ];
  document.getElementById('kpiGrid').innerHTML = kpis.map(k =>
    `<div class="kpi"><div class="label">${{k.label}}</div><div class="val">${{k.val}}</div><div class="sub">${{k.sub}}</div></div>`
  ).join('');

  // 3. Agent 列表
  const maxScore = Math.max(1, ...R.agents.map(a => a.sessions));
  document.getElementById('agentList').innerHTML = R.agents.map(a => {{
    const pct = Math.max(4, Math.round(a.sessions / maxScore * 100));
    const tok = a.total_tokens > 0 ? `${{a.tokens_formatted}} · ` : '';
    return `<div class="agent-row">
      <div><strong>${{a.label}}</strong><span class="tag">${{covText(a.token_coverage)}}</span></div>
      <div class="bar-bg"><div class="bar-fill" style="width:${{pct}}%"></div></div>
      <div>${{tok}}${{a.sessions}} 会话 / ${{a.active_days}} 天</div>
    </div>`;
  }}).join('');

  // 4. 24h 与 12m 图表
  const maxH = Math.max(1, ...R.hourly);
  document.getElementById('hourChart').innerHTML = R.hourly.map((v, h) => {{
    const pct = Math.round(v / maxH * 100);
    const isNight = (h === 23 || h < 5);
    const lbl = (h % 4 === 0) ? String(h).padStart(2, '0') : '';
    return `<div class="col" title="${{h}}:00 -> ${{v}}"><div class="fill ${{isNight ? 'night' : ''}}" style="height:${{Math.max(3, pct)}}%"></div><div class="lbl">${{lbl}}</div></div>`;
  }}).join('');

  const maxM = Math.max(1, ...R.monthly);
  document.getElementById('monthChart').innerHTML = R.monthly.map((v, idx) => {{
    const pct = Math.round(v / maxM * 100);
    return `<div class="col" title="${{idx+1}}月 -> ${{v}}"><div class="fill" style="height:${{Math.max(3, pct)}}%"></div><div class="lbl">${{idx+1}}</div></div>`;
  }}).join('');

  // 5. 项目与亮点
  document.getElementById('projectPills').innerHTML = R.top_projects.map(p => {{
    const name = privacyMode ? p.alias : p.name;
    const tok = p.tokens > 0 ? ` · ${{p.tokens_formatted}}` : '';
    return `<div class="pill"><strong>${{name}}</strong> · ${{p.sessions}} 会话${{tok}}</div>`;
  }}).join('');

  const extraHtml = [
    ...R.extras.map(ex => `<div class="pill">${{ex.label}}：<strong>${{ex.value.toLocaleString()}}</strong></div>`),
    `<div class="pill">礼貌致谢：<strong>${{R.signals.thanks_count}}</strong> 次</div>`,
    `<div class="pill">果断纠偏：<strong>${{R.signals.redirect_count}}</strong> 次</div>`,
  ];
  document.getElementById('extraPills').innerHTML = extraHtml.join('');

  // 6. 口径说明
  const notes = [];
  if (R.token_scope_note) notes.push(`<strong>统计口径：</strong>${{R.token_scope_note}}`);
  for (const nt of (R.notices || [])) {{
    notes.push(`• ${{nt.message}}`);
  }}
  document.getElementById('footnote').innerHTML = notes.join('<br/>');

  // 7. 票根预览
  const topProjName = R.top_projects.length ? (privacyMode ? R.top_projects[0].alias : R.top_projects[0].name) : '日常探索';
  const topModelName = R.top_models.length ? R.top_models[0].model : '—';
  const top3Agents = R.agents.slice(0, 5);
  document.getElementById('receiptCard').innerHTML = `
    <div class="r-head">
      <div>
        <div class="r-title">YEAR IN AI · ${{R.year}} 票根</div>
        <div class="r-sub">${{R.machines.join(' + ')}}</div>
      </div>
      <div class="r-sub">#${{String(S.total_sessions).padStart(4, '0')}}</div>
    </div>
    <div class="r-sep"></div>
    <div class="r-line"><span>活跃天数 / 最长连击</span><strong>${{S.active_days}}d / ${{S.longest_streak}}d</strong></div>
    <div class="r-line"><span>总会话 / 总交互</span><strong>${{S.total_sessions.toLocaleString()}} / ${{S.total_requests.toLocaleString()}}</strong></div>
    <div class="r-line"><span>已记录算力</span><strong>${{S.total_tokens_formatted}}</strong></div>
    <div class="r-line"><span>缓存命中率</span><strong>${{S.cache_hit_rate}}%</strong></div>
    <div class="r-line"><span>参考估算费用</span><strong>${{privacyMode ? 'PRIVATE' : '$' + S.estimated_cost_usd.toLocaleString()}}</strong></div>
    <div class="r-line"><span>主力模型</span><strong>${{topModelName.slice(0, 26)}}</strong></div>
    <div class="r-line"><span>头号项目</span><strong>${{topProjName.slice(0, 24)}}</strong></div>
    <div class="r-sep"></div>
    ${{top3Agents.map(a => `<div class="r-line"><span>${{a.label}}</span><span>${{a.sessions}} 会话${{a.total_tokens > 0 ? ' · ' + a.tokens_formatted : ''}}</span></div>`).join('')}}
    <div class="r-sep"></div>
    <div class="r-stamp">
      <div class="st-top">YEAR ${{R.year}}</div>
      <div class="st-mid">${{R.archetype.title}}</div>
      <div class="st-top">LOCAL ONLY</div>
    </div>
    <div class="r-foot">ALL AGENTS IN ONE · 100% 本地只读生成 · 零云端上传</div>
  `;
}}

async function exportReceiptPng() {{
  const canvas = document.getElementById('receiptCanvas');
  const scale = 2;
  const W = 480;
  const topAgents = R.agents.slice(0, 6);
  const H = 560 + topAgents.length * 28;
  canvas.width = W * scale;
  canvas.height = H * scale;
  const ctx = canvas.getContext('2d');
  ctx.scale(scale, scale);

  // 背景与纸卡（跟随当前主题）
  const T = currentTheme;
  ctx.fillStyle = T.bg;
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = T.receipt_bg;
  ctx.strokeStyle = T.receipt_edge;
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.roundRect(24, 24, W - 48, H - 48, 16);
  ctx.fill();
  ctx.stroke();

  const L = 48, RR = W - 48;
  let y = 64;
  ctx.fillStyle = T.receipt_ink;
  ctx.font = 'bold 20px "Microsoft YaHei UI", "PingFang SC", sans-serif';
  ctx.fillText(`YEAR IN AI · ${{R.year}} 年度票根`, L, y);

  y += 22;
  ctx.fillStyle = T.receipt_sub;
  ctx.font = '12px Consolas, monospace';
  ctx.fillText(`100% LOCAL READ-ONLY · ${{R.machines.join(' + ').slice(0, 34)}}`, L, y);

  function dashLine(yy) {{
    ctx.save();
    ctx.setLineDash([5, 4]);
    ctx.strokeStyle = T.receipt_dash;
    ctx.beginPath(); ctx.moveTo(L, yy); ctx.lineTo(RR, yy); ctx.stroke();
    ctx.restore();
  }}

  function kv(k, v) {{
    ctx.fillStyle = T.receipt_label;
    ctx.font = '13.5px "Microsoft YaHei UI", "PingFang SC", sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(k, L, y);
    ctx.fillStyle = T.receipt_ink;
    ctx.font = 'bold 13.5px Consolas, "Microsoft YaHei UI", monospace';
    ctx.textAlign = 'right';
    ctx.fillText(String(v), RR, y);
    ctx.textAlign = 'left';
    y += 28;
  }}

  y += 16; dashLine(y); y += 28;
  const topProjName = R.top_projects.length ? (privacyMode ? R.top_projects[0].alias : R.top_projects[0].name) : '日常探索';
  const topModelName = R.top_models.length ? R.top_models[0].model : '—';
  kv('活跃天数 / 最长连续', `${{S.active_days}} 天 / ${{S.longest_streak}} 天`);
  kv('总会话 / 总交互轮次', `${{S.total_sessions.toLocaleString()}} / ${{S.total_requests.toLocaleString()}}`);
  kv('已记录算力总量', S.total_tokens_formatted);
  kv('缓存命中率', `${{S.cache_hit_rate}}%`);
  kv('参考估算费用', privacyMode ? '已隐藏' : `$${{S.estimated_cost_usd.toLocaleString()}}`);
  kv('主力模型', topModelName.slice(0, 26));
  kv('头号项目', topProjName.slice(0, 24));
  kv('礼貌致谢 / 果断纠偏', `${{R.signals.thanks_count}} / ${{R.signals.redirect_count}}`);

  y += 4; dashLine(y); y += 26;
  ctx.fillStyle = T.receipt_sub;
  ctx.font = 'bold 12px "Microsoft YaHei UI", sans-serif';
  ctx.fillText('AGENTS BREAKDOWN', L, y);
  y += 24;
  for (const a of topAgents) {{
    const right = a.total_tokens > 0 ? `${{a.sessions}} 会话 · ${{a.tokens_formatted}}` : `${{a.sessions}} 会话 (无Token)`;
    kv(a.label, right);
  }}

  // 主题色印章
  ctx.save();
  ctx.translate(RR - 62, H - 122);
  ctx.rotate(-0.22);
  ctx.fillStyle = T.seal_tint;
  ctx.beginPath(); ctx.arc(0, 0, 48, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = T.seal;
  ctx.lineWidth = 2.5;
  ctx.beginPath(); ctx.arc(0, 0, 48, 0, Math.PI * 2); ctx.stroke();
  ctx.beginPath(); ctx.arc(0, 0, 42, 0, Math.PI * 2); ctx.lineWidth = 1; ctx.stroke();
  ctx.fillStyle = T.seal;
  ctx.textAlign = 'center';
  ctx.font = 'bold 10px Consolas, monospace';
  ctx.fillText(`YEAR ${{R.year}}`, 0, -18);
  ctx.font = 'bold 15px "Microsoft YaHei UI", "PingFang SC", sans-serif';
  ctx.fillText(R.archetype.title, 0, 5);
  ctx.font = '9px Consolas, monospace';
  ctx.fillText('LOCAL ONLY', 0, 23);
  ctx.restore();

  dashLine(H - 64);
  ctx.fillStyle = T.receipt_sub;
  ctx.textAlign = 'center';
  ctx.font = '11px Consolas, "Microsoft YaHei UI", monospace';
  ctx.fillText('ALL AGENTS IN ONE · 100% 本地只读生成 · 零云端上传', W / 2, H - 42);

  const blob = await new Promise(res => canvas.toBlob(res, 'image/png'));
  const fname = `year-in-ai-${{R.year}}-receipt${{privacyMode ? '-private' : ''}}.png`;
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = fname; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);

  let copied = false;
  try {{
    if (navigator.clipboard && window.ClipboardItem) {{
      await navigator.clipboard.write([new ClipboardItem({{ 'image/png': blob }})]);
      copied = true;
    }}
  }} catch (_e) {{}}
  showToast(copied ? `已下载 ${{fname}} 并复制图片到剪贴板` : `已下载高清票根：${{fname}}`);
}}

document.getElementById('btnOpen').addEventListener('click', () => {{
  document.getElementById('envelope').classList.add('hidden');
  document.getElementById('content').classList.remove('hidden');
}});
document.getElementById('btnPrivacy').addEventListener('click', () => {{
  privacyMode = !privacyMode;
  renderAll();
  showToast(privacyMode ? '已隐藏具体金额与真实项目名' : '已恢复显示估算金额与项目名');
}});
document.getElementById('btnCopy').addEventListener('click', async () => {{
  const txt = privacyMode ? currentStyle.mdPriv : currentStyle.mdFull;
  try {{
    await navigator.clipboard.writeText(txt);
    showToast(`已复制「${{currentStyle.name}}」完整来信`);
  }} catch (_e) {{
    showToast('当前浏览器拦截剪贴板，请直接查看同目录 .md 文件');
  }}
}});
document.getElementById('btnResetDefault').addEventListener('click', () => {{
  applyTheme('classic', false);
  applyStyle('classic', false);
  showToast('已恢复默认：温情书信 × 暖纸信笺');
}});
document.getElementById('styleSelect').addEventListener('change', (e) => {{
  applyStyle(e.target.value, true);
}});
document.getElementById('themeSelect').addEventListener('change', (e) => {{
  applyTheme(e.target.value, true);
}});
document.getElementById('btnRandomAll').addEventListener('click', () => {{
  const nextT = pickRandom(THEMES, currentTheme.id);
  const nextS = pickRandom(STYLES, currentStyle.id);
  applyTheme(nextT.id, false);
  applyStyle(nextS.id, false);
  showToast(`已随机搭配：${{nextS.name}} × ${{nextT.name}}`);
}});
document.getElementById('btnPng').addEventListener('click', exportReceiptPng);
document.getElementById('btnPng2').addEventListener('click', exportReceiptPng);

initRandomLook();
</script>
</body>
</html>
"""
