"""Extract token usage from provider responses by duck typing (no SDK imports)."""

from __future__ import annotations

from typing import Any

_INPUT_KEYS = ("input_tokens", "prompt_tokens")
_OUTPUT_KEYS = ("output_tokens", "completion_tokens")


def _get(obj: Any, key: str) -> Any:
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def extract_usage(response: Any) -> tuple[int | None, int | None]:
    """Return ``(input_tokens, output_tokens)`` from a response, or ``(None, None)``.

    Understands objects or dicts exposing ``usage`` with either
    ``input_tokens``/``output_tokens`` or ``prompt_tokens``/``completion_tokens``.
    """
    usage = _get(response, "usage")
    if usage is None:
        return None, None
    inp = next((v for k in _INPUT_KEYS if isinstance(v := _get(usage, k), int)), None)
    out = next((v for k in _OUTPUT_KEYS if isinstance(v := _get(usage, k), int)), None)
    return inp, out
