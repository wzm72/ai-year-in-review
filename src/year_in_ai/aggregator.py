"""全年统计汇总、去重、年度印记判定与 Windows/macOS 双机快照合并引擎。"""

from __future__ import annotations

import calendar
import json
import platform
import socket
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .models import AdapterOutput, ExtraMetric, ScanNotice, SessionRecord, TextSignals, TokenStats

ARCHETYPES: dict[str, dict[str, str]] = {
    "night_lamp": {
        "code": "night_lamp",
        "title": "深夜掌灯人",
        "en": "NIGHT LAMP KEEPER",
        "tagline": "当城市熄灯之后，终端里的光标仍在陪你把难题拆解到最后一公里。",
    },
    "sunset_home": {
        "code": "sunset_home",
        "title": "日落归家人",
        "en": "SUNSET WAYFARER",
        "tagline": "白昼专注推进，入夜懂得合盖，把算力留在工作里，把时间还给生活。",
    },
    "silent_breaker": {
        "code": "silent_breaker",
        "title": "沉默破局人",
        "en": "QUIET BREAKER",
        "tagline": "不满足于差不多就好，敢在关键节点反复推翻重来，直到系统真正跑通。",
    },
    "calm_life": {
        "code": "calm_life",
        "title": "自在生活家",
        "en": "CALM CRAFTSMAN",
        "tagline": "用 AI 拿回节奏与留白，屏幕之外的真实世界同样过得认真尽兴。",
    },
    "steady_path": {
        "code": "steady_path",
        "title": "长路笃行人",
        "en": "STEADY BUILDER",
        "tagline": "不追一时喧嚣，靠日复一日的稳步推进，把想法一点点砌成现实。",
    },
}


def format_tokens(n: int) -> str:
    """将 Token 总量格式化为紧凑可读字符串（B / M / K）。"""
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def build_machine_snapshot(
    year: int,
    outputs: list[AdapterOutput],
    machine_name: str | None = None,
) -> dict[str, Any]:
    """将单机所有适配器结果打包为可跨机合并的轻量快照字典（不含聊天原文）。"""
    host = machine_name or socket.gethostname()
    sessions: list[dict[str, Any]] = []
    extras: list[dict[str, Any]] = []
    notices: list[dict[str, Any]] = []
    roots_by_agent: dict[str, list[str]] = {}

    for out in outputs:
        if out.scanned_roots:
            roots_by_agent[out.agent] = out.scanned_roots
        for s in out.sessions:
            sessions.append(s.to_snapshot_dict())
        for ex in out.extras:
            extras.append({"source": ex.source, "key": ex.key, "label": ex.label, "value": ex.value})
        for nt in out.notices:
            notices.append({"agent": nt.agent, "level": nt.level, "message": nt.message})

    return {
        "schema_version": 1,
        "year": year,
        "machine": host,
        "platform": platform.system(),
        "arch": platform.machine(),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "scanned_roots": roots_by_agent,
        "sessions": sessions,
        "extras": extras,
        "notices": notices,
    }


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_snapshot(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _merge_session_pair(a: SessionRecord, b: SessionRecord) -> SessionRecord:
    """当同一 (agent, session_id) 在多个快照中重复出现时，按较完整记录安全去重。"""
    primary, secondary = (a, b) if (a.tokens.total_tokens, a.request_count) >= (b.tokens.total_tokens, b.request_count) else (b, a)
    if not primary.project and secondary.project:
        primary.project = secondary.project
    if not primary.models and secondary.models:
        primary.models = dict(secondary.models)
    return primary


def aggregate_snapshots(snapshots: list[dict[str, Any]], year: int | None = None) -> dict[str, Any]:
    """汇总一个或多个（如 Windows + macOS）快照，生成完整年度统计报告结构。"""
    if not snapshots:
        raise ValueError("至少需要一个扫描快照")

    target_year = year or int(snapshots[0].get("year") or datetime.now().year)
    machines: list[str] = []
    dedup_sessions: dict[tuple[str, str], SessionRecord] = {}
    extras_map: dict[tuple[str, str], ExtraMetric] = {}
    notices_seen: set[tuple[str, str]] = set()
    notices: list[dict[str, str]] = []
    roots_summary: dict[str, list[str]] = {}

    for snap in snapshots:
        m_label = f"{snap.get('machine', 'unknown')} ({snap.get('platform', '')})".strip()
        if m_label not in machines:
            machines.append(m_label)
        for ag, rlist in (snap.get("scanned_roots") or {}).items():
            cur = roots_summary.setdefault(ag, [])
            for r in rlist:
                if r not in cur:
                    cur.append(r)
        for s_dict in snap.get("sessions") or []:
            rec = SessionRecord.from_snapshot_dict(s_dict)
            key = (rec.agent, rec.session_id)
            if key in dedup_sessions:
                dedup_sessions[key] = _merge_session_pair(dedup_sessions[key], rec)
            else:
                dedup_sessions[key] = rec
        for ex in snap.get("extras") or []:
            ekey = (str(ex.get("source", "")), str(ex.get("key", "")))
            val = int(ex.get("value") or 0)
            if ekey in extras_map:
                extras_map[ekey].value += val
            else:
                extras_map[ekey] = ExtraMetric(ekey[0], ekey[1], str(ex.get("label", ekey[1])), val)
        for nt in snap.get("notices") or []:
            nkey = (str(nt.get("agent", "")), str(nt.get("message", "")))
            if nkey not in notices_seen:
                notices_seen.add(nkey)
                notices.append({"agent": nkey[0], "level": str(nt.get("level", "info")), "message": nkey[1]})

    sessions = list(dedup_sessions.values())

    total_tokens = TokenStats()
    total_signals = TextSignals()
    total_requests = 0
    day_totals: dict[str, int] = {}
    hourly = [0] * 24
    monthly = [0] * 12
    model_counts: dict[str, int] = {}
    project_sessions: dict[str, int] = {}
    project_tokens: dict[str, int] = {}

    agent_buckets: dict[str, dict[str, Any]] = {}
    latest_night_minutes = -1
    latest_night_str = ""
    earliest_ts = 0.0
    latest_ts = 0.0

    for s in sessions:
        total_requests += s.request_count
        total_tokens.add(s.tokens)
        total_signals.add(s.signals)

        if s.first_ts > 0 and (earliest_ts == 0.0 or s.first_ts < earliest_ts):
            earliest_ts = s.first_ts
        if s.last_ts > latest_ts:
            latest_ts = s.last_ts

        # 仅将 00:00-04:59 视为“最晚熬夜时刻”候选
        for ts_cand in (s.first_ts, s.last_ts):
            if ts_cand > 0:
                dt = datetime.fromtimestamp(ts_cand)
                if dt.year == target_year and 0 <= dt.hour < 5:
                    mins = dt.hour * 60 + dt.minute
                    if mins > latest_night_minutes:
                        latest_night_minutes = mins
                        latest_night_str = dt.strftime("%H:%M")

        b = agent_buckets.setdefault(
            s.agent,
            {
                "agent": s.agent,
                "label": s.agent_label,
                "sessions": 0,
                "requests": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "total_tokens": 0,
                "cost_usd": 0.0,
                "days": set(),
                "token_coverages": set(),
            },
        )
        b["sessions"] += 1
        b["requests"] += s.request_count
        b["input_tokens"] += s.tokens.input_tokens
        b["output_tokens"] += s.tokens.output_tokens
        b["cache_read_tokens"] += s.tokens.cache_read_tokens
        b["cache_write_tokens"] += s.tokens.cache_write_tokens
        b["total_tokens"] += s.tokens.total_tokens
        b["cost_usd"] += s.tokens.cost_usd
        b["token_coverages"].add(s.token_coverage)

        for d, cnt in s.day_requests.items():
            if not d.startswith(f"{target_year}-"):
                continue
            day_totals[d] = day_totals.get(d, 0) + max(1, cnt)
            b["days"].add(d)
            try:
                m_idx = int(d[5:7]) - 1
                if 0 <= m_idx < 12:
                    monthly[m_idx] += max(1, cnt)
            except ValueError:
                pass

        for hr, cnt in s.hour_requests.items():
            if 0 <= hr < 24:
                hourly[hr] += cnt

        for m, cnt in s.models.items():
            model_counts[m] = model_counts.get(m, 0) + cnt

        if s.project:
            project_sessions[s.project] = project_sessions.get(s.project, 0) + 1
            project_tokens[s.project] = project_tokens.get(s.project, 0) + s.tokens.total_tokens

    # 日历维度计算
    days_in_year = 366 if calendar.isleap(target_year) else 365
    today = date.today()
    elapsed_days = days_in_year if today.year > target_year else max(1, (today - date(target_year, 1, 1)).days + 1)
    active_days_sorted = sorted(day_totals.keys())
    active_days = len(active_days_sorted)
    rest_days = max(0, elapsed_days - active_days)

    longest_streak = 0
    cur_streak = 0
    prev_d: date | None = None
    for ds in active_days_sorted:
        cur_d = date.fromisoformat(ds)
        if prev_d is not None and (cur_d - prev_d) == timedelta(days=1):
            cur_streak += 1
        else:
            cur_streak = 1
        if cur_streak > longest_streak:
            longest_streak = cur_streak
        prev_d = cur_d

    busiest_day = ""
    busiest_day_reqs = 0
    if day_totals:
        busiest_day, busiest_day_reqs = max(day_totals.items(), key=lambda kv: kv[1])

    # 缓存命中率（仅在有输入/缓存读取的请求中计算）
    cache_denom = total_tokens.input_tokens + total_tokens.cache_read_tokens
    cache_hit_rate = (total_tokens.cache_read_tokens / cache_denom * 100.0) if cache_denom > 0 else 0.0

    # 时段分布与年度印记判定
    total_hour_hits = sum(hourly)
    late_night_hits = hourly[23] + sum(hourly[0:5])
    late_night_ratio = (late_night_hits / total_hour_hits * 100.0) if total_hour_hits > 0 else 0.0
    peak_hour = max(range(24), key=lambda h: hourly[h]) if total_hour_hits > 0 else 14

    redirect_ratio = (total_signals.redirect_count / total_signals.user_messages * 100.0) if total_signals.user_messages > 0 else 0.0
    if late_night_ratio >= 18.0:
        archetype = ARCHETYPES["night_lamp"]
    elif redirect_ratio >= 8.0:
        archetype = ARCHETYPES["silent_breaker"]
    elif late_night_ratio < 4.0 and active_days >= 30:
        archetype = ARCHETYPES["sunset_home"]
    elif active_days < 90:
        archetype = ARCHETYPES["calm_life"]
    else:
        archetype = ARCHETYPES["steady_path"]

    # 整理 Agent 列表（优先按会话与 Token 综合排序）
    agents_list: list[dict[str, Any]] = []
    token_full_agents: list[str] = []
    token_partial_agents: list[str] = []
    token_none_agents: list[str] = []

    for b in agent_buckets.values():
        covs = b.pop("token_coverages")
        if b["total_tokens"] > 0 and "full" in covs:
            cov = "full"
            token_full_agents.append(b["label"])
        elif b["total_tokens"] > 0:
            cov = "partial"
            token_partial_agents.append(b["label"])
        else:
            cov = "none"
            token_none_agents.append(b["label"])
        b["active_days"] = len(b.pop("days"))
        b["token_coverage"] = cov
        b["cost_usd"] = round(b["cost_usd"], 2)
        b["tokens_formatted"] = format_tokens(b["total_tokens"])
        agents_list.append(b)

    agents_list.sort(key=lambda x: (x["total_tokens"], x["sessions"], x["requests"]), reverse=True)

    # Top 模型与 Top 项目（附隐私脱敏代号）
    top_models = [
        {"model": m, "requests": c}
        for m, c in sorted(model_counts.items(), key=lambda kv: kv[1], reverse=True)[:8]
    ]
    ranked_projects = sorted(
        project_sessions.keys(),
        key=lambda p: (project_tokens.get(p, 0), project_sessions[p]),
        reverse=True,
    )[:6]
    top_projects = [
        {
            "name": p,
            "alias": f"项目 {chr(ord('A') + idx)}",
            "sessions": project_sessions[p],
            "tokens": project_tokens.get(p, 0),
            "tokens_formatted": format_tokens(project_tokens.get(p, 0)),
        }
        for idx, p in enumerate(ranked_projects)
    ]

    # 生成透明的 Token 口径说明
    scope_parts: list[str] = []
    if token_full_agents:
        scope_parts.append(f"完整 Token 统计：{'、'.join(token_full_agents)}")
    if token_partial_agents:
        scope_parts.append(f"局部落盘 Token：{'、'.join(token_partial_agents)}")
    if token_none_agents:
        scope_parts.append(f"仅计入会数与交互（本地无 Token 字段）：{'、'.join(token_none_agents)}")

    return {
        "year": target_year,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "machines": machines,
        "scanned_roots": roots_summary,
        "summary": {
            "active_days": active_days,
            "elapsed_days": elapsed_days,
            "rest_days": rest_days,
            "longest_streak": longest_streak,
            "first_active_day": active_days_sorted[0] if active_days_sorted else "",
            "last_active_day": active_days_sorted[-1] if active_days_sorted else "",
            "busiest_day": busiest_day,
            "busiest_day_requests": busiest_day_reqs,
            "total_agents": len(agents_list),
            "total_sessions": len(sessions),
            "total_requests": total_requests,
            "input_tokens": total_tokens.input_tokens,
            "output_tokens": total_tokens.output_tokens,
            "cache_read_tokens": total_tokens.cache_read_tokens,
            "cache_write_tokens": total_tokens.cache_write_tokens,
            "total_tokens": total_tokens.total_tokens,
            "total_tokens_formatted": format_tokens(total_tokens.total_tokens),
            "cache_hit_rate": round(cache_hit_rate, 1),
            "estimated_cost_usd": round(total_tokens.cost_usd, 2),
            "peak_hour": peak_hour,
            "late_night_ratio": round(late_night_ratio, 1),
            "latest_night_time": latest_night_str,
        },
        "archetype": archetype,
        "agents": agents_list,
        "top_models": top_models,
        "top_projects": top_projects,
        "hourly": hourly,
        "monthly": monthly,
        "signals": {
            "user_messages": total_signals.user_messages,
            "assistant_messages": total_signals.assistant_messages,
            "thanks_count": total_signals.thanks_count,
            "redirect_count": total_signals.redirect_count,
            "approve_count": total_signals.approve_count,
        },
        "extras": [
            {"source": ex.source, "key": ex.key, "label": ex.label, "value": ex.value}
            for ex in extras_map.values()
        ],
        "token_scope_note": "；".join(scope_parts),
        "notices": notices,
    }
