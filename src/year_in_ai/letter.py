"""纯本地确定性年度来信 Markdown 文案生成器（支持完整版与隐私脱敏版）。"""

from __future__ import annotations

from typing import Any


def _period_name(hour: int) -> str:
    if 0 <= hour < 5:
        return "凌晨"
    if 5 <= hour < 9:
        return "清晨"
    if 9 <= hour < 12:
        return "上午"
    if 12 <= hour < 14:
        return "午间"
    if 14 <= hour < 18:
        return "下午"
    if 18 <= hour < 21:
        return "傍晚"
    return "深夜"


def render_letter_paragraphs(report: dict[str, Any], privacy: bool = False) -> list[str]:
    """生成年度来信正文段落列表（HTML 与 Markdown 共用同一份内容源）。"""
    year = report["year"]
    s = report["summary"]
    arch = report["archetype"]
    agents = report["agents"]
    top_models = report["top_models"]
    top_projects = report["top_projects"]
    sig = report["signals"]
    extras = report["extras"]

    paras: list[str] = []

    if s["total_sessions"] == 0:
        paras.append(f"在本地档案室里暂时没有找到 {year} 年的 AI 协作记录。如果你把历史目录放在了自定义路径，可以在 sources.toml 中补充后再扫描一次。")
        return paras

    # 第 1 段：时间跨度与总览
    span = f"从 {s['first_active_day']} 到 {s['last_active_day']}" if s["first_active_day"] else f"在 {year} 年"
    p1 = (
        f"{span}，你一共在 **{s['active_days']} 天**里打开了 AI 伙伴，跨越 **{s['total_agents']} 款工具**，"
        f"开启了 **{s['total_sessions']:,} 场对话**、完成了 **{s['total_requests']:,} 轮协作**。"
    )
    if s["longest_streak"] >= 3:
        p1 += f"你最长连续并肩推进了 **{s['longest_streak']} 天**；最密集的一天落在 **{s['busiest_day']}**，单日发起了 **{s['busiest_day_requests']:,} 次**交互。"
    paras.append(p1)

    # 第 2 段：主力工具与算力 / 缓存
    top_ag_names = "、".join(a["label"] for a in agents[:3])
    cost_part = "估算算力费用已按隐私设置隐藏" if privacy else f"按公开单价粗估约 **${s['estimated_cost_usd']:,.2f}**"
    if s["total_tokens"] > 0:
        p2 = (
            f"这一年陪你最久的主力阵容是 **{top_ag_names}**。"
            f"在所有落盘了 Token 的记录里，你一共吞吐了 **{s['total_tokens_formatted']} Tokens**（{cost_part}），"
            f"缓存命中率达到 **{s['cache_hit_rate']:.1f}%**——上下文被养得很扎实，没有把算力白白浪费在重复空转里。"
        )
    else:
        p2 = f"这一年陪你最久的主力阵容是 **{top_ag_names}**，虽然这些本地日志未记录 Token 数，但每一次问答都留在了你的工作流里。"
    if top_models:
        p2 += f"最常点名的模型是 **{top_models[0]['model']}**。"
    paras.append(p2)

    # 第 3 段：重点项目与工具专属亮点（Cursor / One）
    if top_projects:
        proj_str = "、".join(
            f"**{p['alias'] if privacy else p['name']}**（{p['sessions']} 次会话）"
            for p in top_projects[:3]
        )
        p3 = f"把视线拉回代码与文档本身，你投入最多心力的地方在 {proj_str}。"
    else:
        p3 = "你的对话散布在许多零散而具体的日常任务里，每一次提问都在帮现实世界往前挪一步。"

    extra_bits = [f"{ex['label']} **{ex['value']:,}**" for ex in extras if ex["value"] > 0]
    if extra_bits:
        p3 += f"此外，本地档案还记下了这些侧影：{'，'.join(extra_bits)}。"
    paras.append(p3)

    # 第 4 段：作息节奏与对话习惯
    peak_h = s["peak_hour"]
    p4 = f"从时间分布看，你最容易进入心流的时段是 **{_period_name(peak_h)} {peak_h:02d}:00 左右**。"
    if s["latest_night_time"]:
        p4 += f"深夜时段（23:00–05:00）的交互占了 **{s['late_night_ratio']:.1f}%**，档案里最晚的一次灯火亮在 **{s['latest_night_time']}**。"
    if sig["thanks_count"] > 0 or sig["redirect_count"] > 0:
        p4 += (
            f"在与 AI 交流时，你一共对它说了 **{sig['thanks_count']} 次**「谢谢/辛苦了」，"
            f"也果断喊了 **{sig['redirect_count']} 次**「不对/重来/别猜」——既保持礼貌，也始终把方向盘握在自己手里。"
        )
    paras.append(p4)

    # 第 5 段：留白与年度印记寄语
    rest_line = (
        f"今年还有 **{s['rest_days']} 天**你没有打开过任何 AI 终端——那恰恰说明，你在屏幕之外的世界里也过得很认真。"
        if s["rest_days"] > 0
        else "你几乎把这一年的每一天都交给了创造与打磨。"
    )
    p5 = (
        f"{rest_line}信尾票根上替你盖下的年度印记是 **「{arch['title']}」**（{arch['en']}）："
        f"{arch['tagline']} 愿 {year + 1} 年代码少一点意外报错，也愿你在阳光最好的下午，舍得合上电脑去吹吹风。"
    )
    paras.append(p5)

    return paras


def render_letter_markdown(report: dict[str, Any], privacy: bool = False) -> str:
    """渲染完整的 Markdown 年度来信（可直接归档或复制分享）。"""
    year = report["year"]
    s = report["summary"]
    arch = report["archetype"]
    paras = render_letter_paragraphs(report, privacy=privacy)

    lines: list[str] = [
        f"# 致 {year} 年的你 · AI 年度来信",
        "",
        f"> 100% 本地只读生成 · 零云端上传 · 年度印记：**{arch['title']}**",
        f"> 数据来源设备：{', '.join(report['machines'])} ｜ 生成时间：{report['generated_at']}",
        "",
    ]

    for p in paras:
        lines.append(p)
        lines.append("")

    cost_display = "已隐藏" if privacy else f"${s['estimated_cost_usd']:,.2f}"
    lines.extend([
        "---",
        "",
        "## 年度核心数字",
        "",
        f"- **活跃天数 / 留白天数**：{s['active_days']} 天 / {s['rest_days']} 天（最长连续 {s['longest_streak']} 天）",
        f"- **覆盖工具 / 总会话 / 总交互**：{s['total_agents']} 款 / {s['total_sessions']:,} 场 / {s['total_requests']:,} 轮",
        f"- **已记录算力总量**：{s['total_tokens_formatted']} Tokens（缓存命中率 {s['cache_hit_rate']:.1f}%）",
        f"- **参考估算费用**：{cost_display}",
        "",
        "## 各工具分布",
        "",
        "| 工具 | 会话数 | 交互轮次 | 活跃天数 | 已记录 Token | Token 口径 |",
        "| :--- | ---: | ---: | ---: | ---: | :--- |",
    ])
    cov_zh = {"full": "完整", "partial": "局部落盘", "none": "未落盘"}
    for ag in report["agents"]:
        tok_str = ag["tokens_formatted"] if ag["total_tokens"] > 0 else "—"
        lines.append(
            f"| {ag['label']} | {ag['sessions']:,} | {ag['requests']:,} | {ag['active_days']} | {tok_str} | {cov_zh.get(ag['token_coverage'], ag['token_coverage'])} |"
        )

    if report["top_projects"]:
        lines.extend(["", "## 最常投入的项目", ""])
        for p in report["top_projects"]:
            pname = p["alias"] if privacy else p["name"]
            tok_part = f" · {p['tokens_formatted']} Tokens" if p["tokens"] > 0 else ""
            lines.append(f"- **{pname}**：{p['sessions']} 场会话{tok_part}")

    if report.get("token_scope_note"):
        lines.extend(["", "---", "", f"**口径说明**：{report['token_scope_note']}"])

    return "\n".join(lines) + "\n"
