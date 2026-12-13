from types import SimpleNamespace

import pytest

from llmtrace import Price, Tracer, estimate_cost, extract_usage, load_spans, summarize
from llmtrace.cli import main
from llmtrace.pricing import register_price
from llmtrace.report import percentile

PRICING = {"m": Price(input=1.0, output=2.0)}


def fake_response(i=1000, o=500):
    return SimpleNamespace(usage=SimpleNamespace(input_tokens=i, output_tokens=o))


def test_extract_usage_variants():
    assert extract_usage(fake_response(3, 4)) == (3, 4)
    openai_style = SimpleNamespace(usage=SimpleNamespace(prompt_tokens=5, completion_tokens=6))
    assert extract_usage(openai_style) == (5, 6)
    assert extract_usage({"usage": {"input_tokens": 7, "output_tokens": 8}}) == (7, 8)
    assert extract_usage("no usage here") == (None, None)


def test_cost_estimate_and_prefix_match():
    assert estimate_cost("m", 1_000_000, 1_000_000, PRICING) == pytest.approx(3.0)
    assert estimate_cost("m-20250101", 1_000_000, 0, PRICING) == pytest.approx(1.0)
    assert estimate_cost("unknown", 10, 10, PRICING) is None
    assert estimate_cost("m", None, 10, PRICING) is None


def test_register_price_global():
    register_price("global-model", 10.0, 20.0)
    assert estimate_cost("global-model", 1_000_000, 1_000_000) == pytest.approx(30.0)


def test_decorator_records_span():
    t = Tracer(pricing=PRICING)

    @t.trace(name="chat", model="m", tags=["rag"], feature="qa")
    def call():
        return fake_response(1000, 500)

    call()
    (s,) = t.spans
    assert s.name == "chat" and s.status == "ok"
    assert (s.input_tokens, s.output_tokens) == (1000, 500)
    assert s.cost_usd == pytest.approx(0.002)
    assert s.tags == ["rag"] and s.metadata == {"feature": "qa"}
    assert s.duration_ms >= 0


def test_error_is_recorded_and_reraised():
    t = Tracer()

    @t.trace(model="m")
    def boom():
        raise ValueError("bad")

    with pytest.raises(ValueError):
        boom()
    assert t.spans[0].status == "error"
    assert "ValueError: bad" in t.spans[0].error


async def test_async_decorator():
    t = Tracer(pricing=PRICING)

    @t.trace(model="m")
    async def acall():
        return fake_response(10, 10)

    await acall()
    assert t.spans[0].input_tokens == 10


def test_context_manager_manual_usage():
    t = Tracer(pricing=PRICING)
    with t.span("embed", model="m") as s:
        s.set_usage(100, 0)
    assert t.spans[0].cost_usd == pytest.approx(0.0001)


def test_jsonl_roundtrip_and_cli(tmp_path, capsys):
    path = tmp_path / "logs" / "trace.jsonl"
    t = Tracer(path=path, pricing=PRICING)
    for _ in range(3):
        with t.span("chat", model="m") as s:
            s.set_usage(1000, 1000)
    loaded = load_spans(path)
    assert len(loaded) == 3 and loaded[0].name == "chat"

    assert main(["report", str(path)]) == 0
    out = capsys.readouterr().out
    assert "TOTAL" in out and "chat" in out

    assert main(["report", str(path), "--json"]) == 0
    assert '"calls": 3' in capsys.readouterr().out


def test_summarize_groups_and_percentiles():
    t = Tracer(pricing=PRICING)
    for name in ("a", "a", "b"):
        with t.span(name, model="m") as s:
            s.set_usage(1_000_000, 0)
    s = summarize(t.spans)
    assert s["total"]["calls"] == 3
    assert s["by_name"]["a"]["calls"] == 2
    assert s["total"]["cost_usd"] == pytest.approx(3.0)


def test_percentile():
    assert percentile([], 50) == 0.0
    assert percentile([1, 2, 3, 4], 50) == pytest.approx(2.5)
    assert percentile([10], 95) == 10
