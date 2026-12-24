"""自包含离线单页 HTML 报告生成器（信封展信 + 隐私脱敏切换 + Canvas 高清 AI 票根 PNG 导出）。"""

from __future__ import annotations

import html
import json
import re
from typing import Any

from .letter import render_letter_markdown, render_letter_paragraphs


def _md_bold_to_html(text: str) -> str:
    escaped = html.escape(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)


def render_html_report(report: dict[str, Any], default_privacy: bool = False) -> str:
    """生成 100% 离线单文件 HTML（零外链依赖，Windows / macOS 浏览器均可直接打开与导出 PNG）。"""
    year = report["year"]
    arch = report["archetype"]
    paras_full = [_md_bold_to_html(p) for p in render_letter_paragraphs(report, privacy=False)]
    paras_priv = [_md_bold_to_html(p) for p in render_letter_paragraphs(report, privacy=True)]
    md_full = render_letter_markdown(report, privacy=False)
    md_priv = render_letter_markdown(report, privacy=True)

    payload = {
        "report": report,
        "parasFull": paras_full,
        "parasPriv": paras_priv,
        "mdFull": md_full,
        "mdPriv": md_priv,
        "defaultPrivacy": default_privacy,
    }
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
    --paper: #faf7f0;
    --paper-edge: #e4dccb;
    --ink: #1e2229;
    --ink-soft: #575d69;
    --seal: #c84628;
    --accent: #0f766e;
    --accent-2: #184e9e;
    --gold: #b45309;
    --shadow: 0 18px 50px rgba(30, 34, 41, 0.10);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: radial-gradient(circle at top, #f4efe4 0%, var(--bg) 68%);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei UI", "Segoe UI", sans-serif;
    line-height: 1.75;
    padding: 24px 16px 64px;
  }}
  .wrap {{ max-width: 820px; margin: 0 auto; }}
  .topbar {{
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between;
    margin-bottom: 18px;
  }}
  .brand {{ font-size: 13px; letter-spacing: 0.14em; color: var(--ink-soft); font-weight: 700; text-transform: uppercase; }}
  .actions {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  button {{
    border: 1px solid var(--paper-edge); background: var(--paper); color: var(--ink);
    padding: 8px 14px; border-radius: 999px; cursor: pointer; font-size: 13px; font-weight: 600;
    transition: all .15s ease;
  }}
  button:hover {{ transform: translateY(-1px); box-shadow: 0 4px 12px rgba(0,0,0,.08); }}
  button.primary {{ background: var(--seal); color: #fff; border-color: var(--seal); }}
  button.active {{ background: #1e2229; color: #fff; border-color: #1e2229; }}
  .envelope {{
    background: linear-gradient(145deg, #fbf8f1, #f0e8d8);
    border: 1px solid var(--paper-edge); border-radius: 18px; padding: 38px 28px;
    text-align: center; box-shadow: var(--shadow); margin-bottom: 24px;
  }}
  .envelope .eyebrow {{ font-size: 12px; letter-spacing: .2em; color: var(--seal); font-weight: 700; }}
  .envelope h1 {{ margin: 10px 0 8px; font-size: 28px; letter-spacing: 0.02em; }}
  .envelope p {{ margin: 0 0 22px; color: var(--ink-soft); font-size: 14px; }}
  .wax {{
    display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    background: var(--seal); color: #fff; border: none; border-radius: 999px;
    padding: 12px 26px; font-size: 15px; font-weight: 700; box-shadow: 0 8px 20px rgba(200,70,40,.32);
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
    background: rgba(200, 70, 40, 0.05);
  }}
  .seal-badge .cn {{ font-size: 16px; font-weight: 800; letter-spacing: .1em; }}
  .seal-badge .en {{ font-size: 10px; letter-spacing: .12em; opacity: .8; }}
  .letter-body p {{
    margin: 0 0 16px; font-size: 15.5px; color: #242933;
    font-family: Georgia, "PingFang SC", "Microsoft YaHei UI", serif;
  }}
  .letter-body strong {{ color: #111418; }}
  .grid-kpi {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px; margin: 26px 0;
  }}
  .kpi {{
    background: #f3eee2; border: 1px solid var(--paper-edge); border-radius: 12px; padding: 14px 16px;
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
    padding: 8px 0; border-bottom: 1px solid rgba(0,0,0,.05); font-size: 13px;
  }}
  .bar-bg {{ height: 9px; background: #e8e1d2; border-radius: 99px; overflow: hidden; }}
  .bar-fill {{ height: 100%; background: linear-gradient(90deg, var(--accent), var(--accent-2)); border-radius: 99px; }}
  .tag {{
    display: inline-block; font-size: 11px; padding: 1px 7px; border-radius: 99px;
    background: #eae3d5; color: var(--ink-soft); margin-left: 6px;
  }}
  .charts-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 18px; margin-top: 12px; }}
  .chart-card {{ background: #f5f0e5; border: 1px solid var(--paper-edge); border-radius: 12px; padding: 14px; }}
  .chart-card h3 {{ margin: 0 0 10px; font-size: 13px; color: var(--ink-soft); }}
  .mini-bars {{ display: flex; align-items: flex-end; gap: 3px; height: 78px; padding-top: 8px; }}
  .mini-bars .col {{ flex: 1; display: flex; flex-direction: column; align-items: center; height: 100%; justify-content: flex-end; }}
  .mini-bars .fill {{ width: 100%; background: var(--accent-2); border-radius: 3px 3px 0 0; min-height: 2px; opacity: .82; }}
  .mini-bars .fill.night {{ background: var(--seal); }}
  .mini-bars .lbl {{ font-size: 9px; color: var(--ink-soft); margin-top: 4px; }}
  .pills {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }}
  .pill {{ background: #f3eee2; border: 1px solid var(--paper-edge); border-radius: 10px; padding: 8px 12px; font-size: 13px; }}
  .footnote {{
    margin-top: 22px; padding-top: 14px; border-top: 1px solid rgba(0,0,0,.07);
    font-size: 12px; color: var(--ink-soft);
  }}
  .tear {{
    text-align: center; margin: 28px 0 22px; font-size: 12px; color: var(--ink-soft);
    letter-spacing: .16em; position: relative;
  }}
  .tear::before {{
    content: ""; position: absolute; left: 0; right: 0; top: 50%;
    border-top: 2px dashed #cbc2ae; z-index: 0;
  }}
  .tear span {{ background: var(--bg); padding: 0 14px; position: relative; z-index: 1; }}
  .receipt-wrap {{ display: flex; flex-direction: column; align-items: center; gap: 14px; }}
  .receipt-card {{
    width: 100%; max-width: 440px; background: #fffefb; color: #191d24;
    border: 1px solid #dfd7c6; border-radius: 14px; padding: 26px 24px;
    box-shadow: 0 14px 36px rgba(30, 34, 41, 0.11);
    font-family: "SFMono-Regular", Consolas, "Liberation Mono", "Microsoft YaHei UI", monospace;
    position: relative;
  }}
  .r-head {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 1px dashed #ccc3b0; padding-bottom: 12px; }}
  .r-title {{ font-weight: 800; font-size: 15px; letter-spacing: .08em; }}
  .r-sub {{ font-size: 11px; color: #666c78; }}
  .r-line {{ display: flex; justify-content: space-between; font-size: 12.5px; padding: 5px 0; }}
  .r-sep {{ border-top: 1px dashed #d5ccb8; margin: 10px 0; }}
  .r-stamp {{
    position: absolute; right: 20px; bottom: 54px; width: 92px; height: 92px; border-radius: 50%;
    border: 2.5px solid rgba(200,70,40,.85); color: rgba(200,70,40,.9);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    transform: rotate(-14deg); pointer-events: none; background: rgba(200,70,40,.04);
  }}
  .r-stamp .st-top {{ font-size: 9px; letter-spacing: .1em; }}
  .r-stamp .st-mid {{ font-size: 14px; font-weight: 800; margin: 2px 0; }}
  .r-foot {{ text-align: center; font-size: 10.5px; color: #787e8a; margin-top: 12px; letter-spacing: .08em; }}
  .toast {{
    position: fixed; bottom: 22px; left: 50%; transform: translateX(-50%);
    background: #1e2229; color: #fff; padding: 10px 18px; border-radius: 999px;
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
    <div class="brand">YEAR IN AI · {year} · 100% LOCAL READ-ONLY</div>
    <div class="actions">
      <button id="btnPrivacy">隐藏金额与项目名</button>
      <button id="btnCopy">复制来信全文</button>
      <button id="btnPng" class="primary">保存高清 AI 票根 PNG ↓</button>
    </div>
  </div>

  <div id="envelope" class="envelope">
    <div class="eyebrow">YEAR IN AI · {year}</div>
    <h1>致 {year} 年的你：一封来自本地档案室的年度来信</h1>
    <p>100% 本地只读汇总 · 零云端上传 · 附可保存高清 AI 票根</p>
    <button id="btnOpen" class="wax">火漆启封 · 展信阅读</button>
  </div>

  <div id="content" class="hidden">
    <article class="letter-shell">
      <div class="letter-header">
        <div>
          <h1 class="letter-title">致 {year} 年的你 · AI 年度来信</h1>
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
let privacyMode = Boolean(DATA.defaultPrivacy);
const R = DATA.report;
const S = R.summary;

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

  // 1. 正文
  const paras = privacyMode ? DATA.parasPriv : DATA.parasFull;
  document.getElementById('letterBody').innerHTML = paras.map(p => `<p>${{p}}</p>`).join('');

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

  // 背景与纸卡
  ctx.fillStyle = '#EFEADF';
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '#FFFEFB';
  ctx.strokeStyle = '#DDD4C2';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.roundRect(24, 24, W - 48, H - 48, 16);
  ctx.fill();
  ctx.stroke();

  const L = 48, RR = W - 48;
  let y = 64;
  ctx.fillStyle = '#181C23';
  ctx.font = 'bold 20px "Microsoft YaHei UI", "PingFang SC", sans-serif';
  ctx.fillText(`YEAR IN AI · ${{R.year}} 年度票根`, L, y);

  y += 22;
  ctx.fillStyle = '#6B7280';
  ctx.font = '12px Consolas, monospace';
  ctx.fillText(`100% LOCAL READ-ONLY · ${{R.machines.join(' + ').slice(0, 34)}}`, L, y);

  function dashLine(yy) {{
    ctx.save();
    ctx.setLineDash([5, 4]);
    ctx.strokeStyle = '#D2C8B4';
    ctx.beginPath(); ctx.moveTo(L, yy); ctx.lineTo(RR, yy); ctx.stroke();
    ctx.restore();
  }}

  function kv(k, v) {{
    ctx.fillStyle = '#4B5563';
    ctx.font = '13.5px "Microsoft YaHei UI", "PingFang SC", sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(k, L, y);
    ctx.fillStyle = '#111827';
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
  ctx.fillStyle = '#6B7280';
  ctx.font = 'bold 12px "Microsoft YaHei UI", sans-serif';
  ctx.fillText('AGENTS BREAKDOWN', L, y);
  y += 24;
  for (const a of topAgents) {{
    const right = a.total_tokens > 0 ? `${{a.sessions}} 会话 · ${{a.tokens_formatted}}` : `${{a.sessions}} 会话 (无Token)`;
    kv(a.label, right);
  }}

  // 红色印章
  ctx.save();
  ctx.translate(RR - 62, H - 122);
  ctx.rotate(-0.22);
  ctx.strokeStyle = 'rgba(200, 70, 40, 0.85)';
  ctx.lineWidth = 2.5;
  ctx.beginPath(); ctx.arc(0, 0, 48, 0, Math.PI * 2); ctx.stroke();
  ctx.beginPath(); ctx.arc(0, 0, 42, 0, Math.PI * 2); ctx.lineWidth = 1; ctx.stroke();
  ctx.fillStyle = '#C84628';
  ctx.textAlign = 'center';
  ctx.font = 'bold 10px Consolas, monospace';
  ctx.fillText(`YEAR ${{R.year}}`, 0, -18);
  ctx.font = 'bold 15px "Microsoft YaHei UI", "PingFang SC", sans-serif';
  ctx.fillText(R.archetype.title, 0, 5);
  ctx.font = '9px Consolas, monospace';
  ctx.fillText('LOCAL ONLY', 0, 23);
  ctx.restore();

  dashLine(H - 64);
  ctx.fillStyle = '#7C828D';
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
  const txt = privacyMode ? DATA.mdPriv : DATA.mdFull;
  try {{
    await navigator.clipboard.writeText(txt);
    showToast('已复制整封年度来信全文');
  }} catch (_e) {{
    showToast('当前浏览器拦截剪贴板，请直接查看同目录 .md 文件');
  }}
}});
document.getElementById('btnPng').addEventListener('click', exportReceiptPng);
document.getElementById('btnPng2').addEventListener('click', exportReceiptPng);

renderAll();
</script>
</body>
</html>
"""
