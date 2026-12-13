"""Price table (USD per 1M tokens) used to estimate cost.

The defaults below are **illustrative placeholders**, not authoritative prices.
Provider pricing changes often: register your own with :func:`register_price`
or pass a ``pricing`` mapping to :class:`llmtrace.Tracer`.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Price:
    """Price per 1,000,000 tokens, in USD."""

    input: float
    output: float


DEFAULT_PRICING: dict[str, Price] = {
    "example-small": Price(input=0.25, output=1.25),
    "example-large": Price(input=3.00, output=15.00),
}

_registry: dict[str, Price] = dict(DEFAULT_PRICING)


def register_price(model: str, input_per_mtok: float, output_per_mtok: float) -> None:
    """Register or override the price of ``model`` globally."""
    _registry[model] = Price(input_per_mtok, output_per_mtok)


def get_price(model: str | None, pricing: dict[str, Price] | None = None) -> Price | None:
    """Look up a price. Tries the per-tracer mapping first, then the global registry.

    Matching is exact first, then by longest registered prefix, so a dated model
    id such as ``my-model-20250101`` resolves to a ``my-model`` entry.
    """
    if not model:
        return None
    for table in (pricing or {}, _registry):
        if model in table:
            return table[model]
        prefixes = [k for k in table if model.startswith(k)]
        if prefixes:
            return table[max(prefixes, key=len)]
    return None


def estimate_cost(
    model: str | None,
    input_tokens: int | None,
    output_tokens: int | None,
    pricing: dict[str, Price] | None = None,
) -> float | None:
    """Return estimated cost in USD, or ``None`` if the model or usage is unknown."""
    price = get_price(model, pricing)
    if price is None or input_tokens is None or output_tokens is None:
        return None
    return (input_tokens * price.input + output_tokens * price.output) / 1_000_000
