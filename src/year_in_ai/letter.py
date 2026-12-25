"""纯本地确定性年度来信 Markdown 文案生成器（4 套文风模板 × 完整/隐私双模式）。"""

from __future__ import annotations

from typing import Any

# 4 套独立文风模板元数据（与 HTML 配色主题正交组合：4 × 11 = 44 种搭配）
LETTER_STYLES: list[dict[str, str]] = [
    {
        "id": "classic",
        "name": "温情书信",
        "body_class": "style-classic",
        "envelope_eyebrow": "YEAR IN AI · {year}",
        "envelope_title": "致 {year} 年的你：一封来自本地档案室的年度来信",
        "envelope_sub": "100% 本地只读汇总 · 零云端上传 · 附可保存高清 AI 票根",
        "open_btn": "火漆启封 · 展信阅读",
        "letter_title": "致 {year} 年的你 · AI 年度来信",
        "md_heading": "# 致 {year} 年的你 · AI 年度来信",
    },
    {
        "id": "humor",
        "name": "幽默吐槽",
        "body_class": "style-humor",
        "envelope_eyebrow": "FRIENDLY ROAST · {year}",
        "envelope_title": "这一年，AI 在你电脑里经历了什么？",
        "envelope_sub": "纯本地扒拉出来的年度搞笑战报 · 可放心截图发朋友圈",
        "open_btn": "拆开看看有多离谱",
        "letter_title": "{year} AI 驯化实录 · 年度吐槽报告",
        "md_heading": "# {year} AI 驯化实录 · 年度吐槽报告",
    },
    {
        "id": "roast",
        "name": "犀利锐评",
        "body_class": "style-roast",
        "envelope_eyebrow": "NO FLUFF · {year}",
        "envelope_title": "{year} AI 协作锐评：少点鸡汤，先看真账",
        "envelope_sub": "本地日志不会撒谎 · 夸得实在，拆台也不客气",
        "open_btn": "翻开年度锐评",
        "letter_title": "{year} 年度锐评 · 真实协作档案",
        "md_heading": "# {year} 年度锐评 · 真实协作档案",
    },
    {
        "id": "poetic",
        "name": "杂志诗笺",
        "body_class": "style-poetic",
        "envelope_eyebrow": "ESSAY · {year}",
        "envelope_title": "光标与四季：{year} 年的灯火手记",
        "envelope_sub": "把散落在终端里的日子，折成一页安静的纸",
        "open_btn": "翻开这一页",
        "letter_title": "光标与四季 · {year}",
        "md_heading": "# 光标与四季 · {year}",
    },
]

_STYLE_MAP: dict[str, dict[str, str]] = {s["id"]: s for s in LETTER_STYLES}


def get_letter_style(style_id: str) -> dict[str, str]:
    """根据文风 ID 获取模板元数据，未知 ID 回退至 classic。"""
    return _STYLE_MAP.get(style_id, _STYLE_MAP["classic"])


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


def _build_ctx(report: dict[str, Any], privacy: bool) -> dict[str, Any]:
    """提取各文风共用的安全展示字段，统一处理隐私脱敏与空值兜底。"""
    s = report["summary"]
    agents = report["agents"]
    top_models = report["top_models"]
    top_projects = report["top_projects"]
    extras = [ex for ex in report["extras"] if ex["value"] > 0]
    proj_items = [
        {
            "name": p["alias"] if privacy else p["name"],
            "sessions": p["sessions"],
        }
        for p in top_projects[:3]
    ]
    return {
        "year": report["year"],
        "s": s,
        "arch": report["archetype"],
        "agents": agents,
        "top_ag_names": "、".join(a["label"] for a in agents[:3]),
        "top_model": top_models[0]["model"] if top_models else "",
        "proj_items": proj_items,
        "proj_str": "、".join(f"**{p['name']}**（{p['sessions']} 次会话）" for p in proj_items),
        "extras_str": "，".join(f"{ex['label']} **{ex['value']:,}**" for ex in extras),
        "sig": report["signals"],
        "cost_hidden": privacy,
        "cost_str": "已隐藏" if privacy else f"${s['estimated_cost_usd']:,.2f}",
        "peak_h": s["peak_hour"],
        "peak_period": _period_name(s["peak_hour"]),
        "span": f"从 {s['first_active_day']} 到 {s['last_active_day']}" if s["first_active_day"] else f"在 {report['year']} 年",
    }


def _render_classic(c: dict[str, Any]) -> list[str]:
    s, arch, sig, year = c["s"], c["arch"], c["sig"], c["year"]
    paras: list[str] = []

    p1 = (
        f"{c['span']}，你一共在 **{s['active_days']} 天**里打开了 AI 伙伴，跨越 **{s['total_agents']} 款工具**，"
        f"开启了 **{s['total_sessions']:,} 场对话**、完成了 **{s['total_requests']:,} 轮协作**。"
    )
    if s["longest_streak"] >= 3:
        p1 += f"你最长连续并肩推进了 **{s['longest_streak']} 天**；最密集的一天落在 **{s['busiest_day']}**，单日发起了 **{s['busiest_day_requests']:,} 次**交互。"
    paras.append(p1)

    cost_part = "估算算力费用已按隐私设置隐藏" if c["cost_hidden"] else f"按公开单价粗估约 **{c['cost_str']}**"
    if s["total_tokens"] > 0:
        p2 = (
            f"这一年陪你最久的主力阵容是 **{c['top_ag_names']}**。"
            f"在所有落盘了 Token 的记录里，你一共吞吐了 **{s['total_tokens_formatted']} Tokens**（{cost_part}），"
            f"缓存命中率达到 **{s['cache_hit_rate']:.1f}%**——上下文被养得很扎实，没有把算力白白浪费在重复空转里。"
        )
    else:
        p2 = f"这一年陪你最久的主力阵容是 **{c['top_ag_names']}**，虽然这些本地日志未记录 Token 数，但每一次问答都留在了你的工作流里。"
    if c["top_model"]:
        p2 += f"最常点名的模型是 **{c['top_model']}**。"
    paras.append(p2)

    if c["proj_str"]:
        p3 = f"把视线拉回代码与文档本身，你投入最多心力的地方在 {c['proj_str']}。"
    else:
        p3 = "你的对话散布在许多零散而具体的日常任务里，每一次提问都在帮现实世界往前挪一步。"
    if c["extras_str"]:
        p3 += f"此外，本地档案还记下了这些侧影：{c['extras_str']}。"
    paras.append(p3)

    p4 = f"从时间分布看，你最容易进入心流的时段是 **{c['peak_period']} {c['peak_h']:02d}:00 左右**。"
    if s["latest_night_time"]:
        p4 += f"深夜时段（23:00–05:00）的交互占了 **{s['late_night_ratio']:.1f}%**，档案里最晚的一次灯火亮在 **{s['latest_night_time']}**。"
    if sig["thanks_count"] > 0 or sig["redirect_count"] > 0:
        p4 += (
            f"在与 AI 交流时，你一共对它说了 **{sig['thanks_count']} 次**「谢谢/辛苦了」，"
            f"也果断喊了 **{sig['redirect_count']} 次**「不对/重来/别猜」——既保持礼貌，也始终把方向盘握在自己手里。"
        )
    paras.append(p4)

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


def _render_humor(c: dict[str, Any]) -> list[str]:
    s, arch, sig, year = c["s"], c["arch"], c["sig"], c["year"]
    paras: list[str] = []

    p1 = (
        f"说出来你可能不信：{year} 年你一共宠幸了 **{s['total_agents']} 款** AI 工具，"
        f"开了 **{s['total_sessions']:,} 场**「帮我看看」，发了 **{s['total_requests']:,} 条**灵魂拷问。"
        f"光是最猛的那天 **{s['busiest_day']}**，你就敲了 **{s['busiest_day_requests']:,} 轮**——键盘没冒烟算它质量过硬。"
    )
    paras.append(p1)

    if s["total_tokens"] > 0:
        cost_joke = "具体花了多少钱？隐私模式已帮你把账单藏好，怕你心疼" if c["cost_hidden"] else f"账面粗算烧掉 **{c['cost_str']}**（别慌，大部分都换成了下班时间）"
        p2 = (
            f"你的年度「外包天团」前三名是 **{c['top_ag_names']}**，"
            f"硬生生吞下了 **{s['total_tokens_formatted']} Tokens**，缓存命中率居然高达 **{s['cache_hit_rate']:.1f}%**——"
            f"连 AI 都背熟了你的需求套路。{cost_joke}。"
        )
    else:
        p2 = f"你的年度「外包天团」前三名是 **{c['top_ag_names']}**，虽然没记账 Token，但你的问题它可是一条没落下。"
    if c["top_model"]:
        p2 += f"其中最累的打工人非 **{c['top_model']}** 莫属。"
    paras.append(p2)

    if c["proj_str"]:
        p3 = f"翻开本地聊天记录，出镜率最高的主角是 {c['proj_str']}——要是这些项目会说话，高低得给你发面锦旗。"
    else:
        p3 = "你的提问主打一个「随用随叫、包治百病」，哪里卡壳就把 AI 扔去哪里救火。"
    if c["extras_str"]:
        p3 += f"顺手一查还有这些副产品：{c['extras_str']}。"
    paras.append(p3)

    p4 = f"你最上头干活的时段是 **{c['peak_period']} {c['peak_h']:02d}:00 左右**。"
    if s["latest_night_time"]:
        p4 += f"最晚一次跟 AI 互道「再改最后一版」是在 **{s['latest_night_time']}**（熬夜比例 **{s['late_night_ratio']:.1f}%**）。"
    if sig["thanks_count"] > 0 or sig["redirect_count"] > 0:
        p4 += (
            f"更绝的是你的沟通艺术：**{sig['thanks_count']} 次**客气地说「谢谢/辛苦了」，"
            f"转身又甩出 **{sig['redirect_count']} 次**「不对/重来/别猜」——典型「先礼后兵」甲方气质。"
        )
    paras.append(p4)

    rest_joke = (
        f"还好今年有 **{s['rest_days']} 天**你彻底没碰 AI，证明你还没把自己活成纯代码。"
        if s["rest_days"] > 0
        else "好家伙，今年几乎天天全勤，AI 休年假你都不休。"
    )
    p5 = (
        f"{rest_joke}特颁发年度称号 **「{arch['title']}」**（{arch['en']}）！"
        f"{arch['tagline']} {year + 1} 年祝你提问一次出对，bug 自己认错。"
    )
    paras.append(p5)
    return paras


def _render_roast(c: dict[str, Any]) -> list[str]:
    s, arch, sig, year = c["s"], c["arch"], c["sig"], c["year"]
    paras: list[str] = []

    p1 = (
        f"**先说结论**：{year} 年你不是在「尝鲜 AI」，而是真的把它编进了生产线。"
        f"**{s['active_days']} 个活跃日**、**{s['total_sessions']:,} 场对话**、**{s['total_requests']:,} 轮交互**，"
        f"最长连击 **{s['longest_streak']} 天**——这份产出密度，已经甩开大多数只会收藏提示词的人。"
    )
    paras.append(p1)

    if s["total_tokens"] > 0:
        cost_seg = "（费用已隐藏）" if c["cost_hidden"] else f"，折合估算成本 **{c['cost_str']}**"
        p2 = (
            f"**算力账单没虚胖**：你把主力押在 **{c['top_ag_names']}** 上，"
            f"累计吞吐 **{s['total_tokens_formatted']} Tokens**{cost_seg}。"
            f"**{s['cache_hit_rate']:.1f}%** 的缓存命中率很能说明问题——你不是想到哪说到哪的盲问派，而是真懂上下文复用。"
        )
    else:
        p2 = f"**工具选型很务实**：核心战力集中在 **{c['top_ag_names']}**，没把时间浪费在频繁换玩具上。"
    if c["top_model"]:
        p2 += f"最信赖的主力模型是 **{c['top_model']}**。"
    paras.append(p2)

    if c["proj_str"]:
        p3 = f"**精力押注够集中**：最重头的投入落在 {c['proj_str']}，没有把一年拆成一百个半成品。"
    else:
        p3 = "**任务足够杂**：零散问题覆盖广，不过明年或许值得挑一两个主线项目把杠杆拉到最大。"
    if c["extras_str"]:
        p3 += f"旁证数据：{c['extras_str']}。"
    paras.append(p3)

    roast_line = ""
    if s["latest_night_time"] and s["late_night_ratio"] >= 15:
        roast_line = f"不过该吐槽的得吐槽：深夜（23:00–05:00）占了 **{s['late_night_ratio']:.1f}%**，最晚亮灯 **{s['latest_night_time']}**——AI 不会过劳，但你的发际线和睡眠会。"
    elif s["latest_night_time"]:
        roast_line = f"作息算克制：虽然最晚一次拖到了 **{s['latest_night_time']}**，但整体深夜占比只有 **{s['late_night_ratio']:.1f}%**，没把自己熬穿。"
    p4 = f"**作息与掌控力**：黄金效率窗在 **{c['peak_period']} {c['peak_h']:02d}:00 左右**。{roast_line}"
    if sig["redirect_count"] > 0 or sig["thanks_count"] > 0:
        p4 += (
            f" 你说了 **{sig['redirect_count']} 次**「不对/重来」，也留了 **{sig['thanks_count']} 次**礼貌致谢。"
            f"直觉判断没丢，没被大模型带着跑，这点很加分。"
        )
    paras.append(p4)

    p5 = (
        f"**年度定性：「{arch['title']}」**（{arch['en']}）。{arch['tagline']}"
        f" **{year + 1} 年建议**：继续把重复劳动扔给 AI，但别再拿休息时间填需求的坑。"
    )
    paras.append(p5)
    return paras


def _render_poetic(c: dict[str, Any]) -> list[str]:
    s, arch, sig, year = c["s"], c["arch"], c["sig"], c["year"]
    paras: list[str] = []

    p1 = (
        f"{year} 年的日历翻过了 **{s['active_days']} 个**有光的日子，"
        f"**{s['total_sessions']:,} 次**叩问，**{s['total_requests']:,} 声**回响。"
        f"最长的那段并肩，连成了 **{s['longest_streak']} 天**无声的潮汐。"
    )
    paras.append(p1)

    if s["total_tokens"] > 0:
        p2 = (
            f"**{c['top_ag_names']}** 陪你走过了大半程。"
            f"**{s['total_tokens_formatted']} Tokens** 化作字句流过屏幕，"
            f"**{s['cache_hit_rate']:.1f}%** 的记忆没有散去，像旧书页里折好的角。"
        )
    else:
        p2 = f"**{c['top_ag_names']}** 陪你走过了大半程，每一次停顿与落笔，都被安静地收进本地档案。"
    if c["top_model"]:
        p2 += f"常在灯下应答你的名字，是 **{c['top_model']}**。"
    paras.append(p2)

    if c["proj_str"]:
        p3 = f"那些反复打磨的夜晚，大多留给了 {c['proj_str']}。"
    else:
        p3 = "你的提问散在寻常烟火里，每一件小事，都值得认真作答。"
    paras.append(p3)

    night_line = f"最深的一次夜色，停在 **{s['latest_night_time']}**。" if s["latest_night_time"] else "你把大多数灵感，都留给了清醒的白昼。"
    p4 = (
        f"心流总在 **{c['peak_period']} {c['peak_h']:02d}:00** 悄然落座。{night_line}"
        f" **{sig['thanks_count']} 句**轻声致谢，**{sig['redirect_count']} 次**笃定转身——温柔与清醒，你都留着。"
    )
    paras.append(p4)

    rest_line = f"余下 **{s['rest_days']} 天**没有打开终端，风声、饭香与人群，都在替你书写另一半年度。" if s["rest_days"] > 0 else "四季更迭之间，你几乎没有放下手中的造物。"
    p5 = f"{rest_line}这一年盖下的印记，是 **「{arch['title']}」**。{arch['tagline']}"
    paras.append(p5)
    return paras


def render_letter_paragraphs(report: dict[str, Any], privacy: bool = False, style: str = "classic") -> list[str]:
    """生成指定文风的年度来信正文段落列表（HTML 与 Markdown 共用同一份内容源）。"""
    year = report["year"]
    if report["summary"]["total_sessions"] == 0:
        return [
            f"在本地档案室里暂时没有找到 {year} 年的 AI 协作记录。如果你把历史目录放在了自定义路径，可以在 sources.toml 中补充后再扫描一次。"
        ]

    ctx = _build_ctx(report, privacy=privacy)
    style_id = get_letter_style(style)["id"]
    if style_id == "humor":
        return _render_humor(ctx)
    if style_id == "roast":
        return _render_roast(ctx)
    if style_id == "poetic":
        return _render_poetic(ctx)
    return _render_classic(ctx)


def render_letter_markdown(report: dict[str, Any], privacy: bool = False, style: str = "classic") -> str:
    """渲染指定文风的完整 Markdown 年度来信（可直接归档或复制分享）。"""
    year = report["year"]
    s = report["summary"]
    arch = report["archetype"]
    meta = get_letter_style(style)
    paras = render_letter_paragraphs(report, privacy=privacy, style=meta["id"])

    lines: list[str] = [
        meta["md_heading"].format(year=year),
        "",
        f"> 100% 本地只读生成 · 文风：**{meta['name']}** · 年度印记：**{arch['title']}**",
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
