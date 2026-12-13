"""Aggregate spans into a summary and render it as text."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from .core import Span


def percentile(values: list[float], q: float) -> float:
    """Linear-interpolated percentile, ``q`` in [0, 100]. Empty input gives 0.0."""
    if not values:
        return 0.0
    xs = sorted(values)
    pos = (len(xs) - 1) * q / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def _group(spans: list[Span]) -> dict[str, Any]:
    lat = [s.duration_ms for s in spans]
    costs = [s.cost_usd for s in spans if s.cost_usd is not None]
    return {
        "calls": len(spans),
        "errors": sum(s.status == "error" for s in spans),
        "input_tokens": sum(s.input_tokens or 0 for s in spans),
        "output_tokens": sum(s.output_tokens or 0 for s in spans),
        "cost_usd": round(sum(costs), 6),
        "latency_ms_p50": round(percentile(lat, 50), 2),
        "latency_ms_p95": round(percentile(lat, 95), 2),
    }


def summarize(spans: Iterable[Span]) -> dict[str, Any]:
    """Return overall totals plus a per-name breakdown."""
    spans = list(spans)
    by_name: dict[str, list[Span]] = defaultdict(list)
    for s in spans:
        by_name[s.name].append(s)
    return {"total": _group(spans), "by_name": {k: _group(v) for k, v in by_name.items()}}


def format_table(summary: dict[str, Any]) -> str:
    """Render :func:`summarize` output as a fixed-width text table."""
    cols = ["calls", "errors", "input_tokens", "output_tokens", "cost_usd",
            "latency_ms_p50", "latency_ms_p95"]
    rows = [("TOTAL", summary["total"])] + sorted(summary["by_name"].items())
    width = max(len(n) for n, _ in rows)
    head = f"{'name':<{width}}  " + "  ".join(f"{c:>14}" for c in cols)
    lines = [head, "-" * len(head)]
    for name, g in rows:
        lines.append(f"{name:<{width}}  " + "  ".join(f"{g[c]:>14}" for c in cols))
    return "\n".join(lines)
