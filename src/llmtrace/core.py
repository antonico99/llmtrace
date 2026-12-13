"""Core tracer: spans, decorator, context manager, JSONL sink."""

from __future__ import annotations

import functools
import inspect
import json
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .pricing import Price, estimate_cost
from .usage import extract_usage


@dataclass
class Span:
    """One recorded LLM call (or any timed operation)."""

    name: str
    model: str | None = None
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    started_at: float = field(default_factory=time.time)
    duration_ms: float = 0.0
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    status: str = "ok"
    error: str | None = None
    tags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def set_usage(self, input_tokens: int | None, output_tokens: int | None) -> None:
        self.input_tokens, self.output_tokens = input_tokens, output_tokens

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class Tracer:
    """Collects spans in memory and optionally appends them to a JSONL file.

    Thread-safe. Works as a decorator (sync or async) or a context manager.
    """

    def __init__(
        self,
        path: str | Path | None = None,
        pricing: dict[str, Price] | None = None,
        default_tags: list[str] | None = None,
    ) -> None:
        self.path = Path(path) if path else None
        self.pricing = pricing
        self.default_tags = list(default_tags or [])
        self.spans: list[Span] = []
        self._lock = threading.Lock()
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    # -- recording ---------------------------------------------------------
    def _finish(self, span: Span, t0: float) -> None:
        span.duration_ms = (time.perf_counter() - t0) * 1000
        if span.cost_usd is None:
            span.cost_usd = estimate_cost(
                span.model, span.input_tokens, span.output_tokens, self.pricing
            )
        with self._lock:
            self.spans.append(span)
            if self.path:
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(span.to_dict(), ensure_ascii=False) + "\n")

    @contextmanager
    def span(
        self,
        name: str,
        model: str | None = None,
        tags: list[str] | None = None,
        **metadata: Any,
    ) -> Iterator[Span]:
        """Context manager. Set usage manually via ``span.set_usage(in, out)``."""
        s = Span(name=name, model=model, tags=self.default_tags + list(tags or []),
                 metadata=metadata)
        t0 = time.perf_counter()
        try:
            yield s
        except BaseException as exc:
            s.status, s.error = "error", f"{type(exc).__name__}: {exc}"
            raise
        finally:
            self._finish(s, t0)

    def trace(
        self,
        name: str | None = None,
        model: str | None = None,
        tags: list[str] | None = None,
        usage_fn: Callable[[Any], tuple[int | None, int | None]] = extract_usage,
        **metadata: Any,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorator. Token usage is read from the return value via ``usage_fn``."""

        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            label = name or fn.__qualname__

            def record(s: Span, result: Any) -> None:
                s.set_usage(*usage_fn(result))

            if inspect.iscoroutinefunction(fn):

                @functools.wraps(fn)
                async def awrapper(*a: Any, **kw: Any) -> Any:
                    with self.span(label, model, tags, **metadata) as s:
                        result = await fn(*a, **kw)
                        record(s, result)
                        return result

                return awrapper

            @functools.wraps(fn)
            def wrapper(*a: Any, **kw: Any) -> Any:
                with self.span(label, model, tags, **metadata) as s:
                    result = fn(*a, **kw)
                    record(s, result)
                    return result

            return wrapper

        return decorator

    # -- reading -----------------------------------------------------------
    def summary(self) -> dict[str, Any]:
        from .report import summarize

        return summarize(self.spans)


def load_spans(path: str | Path) -> list[Span]:
    """Read spans back from a JSONL file written by :class:`Tracer`."""
    spans: list[Span] = []
    with Path(path).open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                spans.append(Span(**json.loads(line)))
    return spans
