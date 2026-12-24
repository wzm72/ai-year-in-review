"""主流模型近似单价表（USD / 1M tokens），仅作本地估算参考。"""

from __future__ import annotations

# (input_per_1m, output_per_1m, cache_read_per_1m, cache_write_per_1m)
MODEL_RATES: list[tuple[str, tuple[float, float, float, float]]] = [
    ("claude-opus-4", (15.0, 75.0, 1.5, 18.75)),
    ("claude-4.5-opus", (15.0, 75.0, 1.5, 18.75)),
    ("claude-sonnet-4", (3.0, 15.0, 0.3, 3.75)),
    ("claude-3-7-sonnet", (3.0, 15.0, 0.3, 3.75)),
    ("claude-3-5-sonnet", (3.0, 15.0, 0.3, 3.75)),
    ("claude-haiku", (0.8, 4.0, 0.08, 1.0)),
    ("gpt-5.4", (2.5, 15.0, 0.25, 2.5)),
    ("gpt-5.3", (2.0, 12.0, 0.2, 2.0)),
    ("gpt-5.2", (1.75, 14.0, 0.175, 1.75)),
    ("gpt-5.1", (1.25, 10.0, 0.125, 1.25)),
    ("gpt-5-mini", (0.25, 2.0, 0.025, 0.25)),
    ("gpt-5", (1.25, 10.0, 0.125, 1.25)),
    ("gpt-4.1", (2.0, 8.0, 0.5, 2.0)),
    ("gpt-4o-mini", (0.15, 0.6, 0.075, 0.15)),
    ("gpt-4o", (2.5, 10.0, 1.25, 2.5)),
    ("o3", (2.0, 8.0, 0.5, 2.0)),
    ("o4-mini", (1.1, 4.4, 0.275, 1.1)),
    ("gemini-2.5-pro", (1.25, 10.0, 0.31, 1.25)),
    ("gemini-2.5-flash", (0.15, 0.6, 0.0375, 0.15)),
    ("gemini-3", (2.0, 12.0, 0.2, 2.0)),
    ("gemini-4", (2.0, 12.0, 0.2, 2.0)),
    ("deepseek", (0.27, 1.1, 0.07, 0.27)),
    ("kimi", (0.6, 2.5, 0.15, 0.6)),
    ("glm", (0.5, 2.0, 0.1, 0.5)),
    ("qwen", (0.4, 1.6, 0.1, 0.4)),
    ("grok", (3.0, 15.0, 0.75, 3.0)),
    ("composer", (1.25, 10.0, 0.125, 1.25)),
]

DEFAULT_RATE = (1.5, 8.0, 0.2, 1.5)


def estimate_cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
) -> float:
    """根据模型名前缀与 Token 数量估算参考费用（USD）。"""
    m = (model or "").lower()
    rate = DEFAULT_RATE
    for prefix, r in MODEL_RATES:
        if prefix in m:
            rate = r
            break
    in_r, out_r, cr_r, cw_r = rate
    return (
        max(0, input_tokens) * in_r
        + max(0, output_tokens) * out_r
        + max(0, cache_read_tokens) * cr_r
        + max(0, cache_write_tokens) * cw_r
    ) / 1_000_000.0
