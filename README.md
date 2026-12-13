# llmtrace

[![CI](https://github.com/antonico99/rag-eval-bench/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/antonico99/rag-eval-bench/actions/workflows/ci.yml)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)

Tiny, **zero-dependency** tracing for LLM calls. Wrap a function, get latency,
token usage, estimated cost and errors in a JSONL file, then summarise it from the CLI.

It is provider-agnostic: token usage is read by duck typing from Anthropic-style
(`input_tokens`/`output_tokens`) and OpenAI-style (`prompt_tokens`/`completion_tokens`)
responses, without importing any SDK.

## Why

Most LLM apps ship with no answer to "what does this feature cost and how slow is it?"
Full observability platforms are great but heavy. `llmtrace` is the 300-line version you
can drop into a prototype, an eval run or a CI job.

## Install

```bash
pip install -e .          # from a clone
pip install -e ".[dev]"   # with test and lint tools
```

## Usage

```python
from llmtrace import Tracer, register_price

register_price("my-model", input_per_mtok=3.0, output_per_mtok=15.0)  # your real prices
tracer = Tracer(path="trace.jsonl", default_tags=["prod"])

@tracer.trace(name="answer", model="my-model")
def ask(prompt: str):
    return client.messages.create(...)      # return value carries .usage

# async functions work the same way; manual spans too:
with tracer.span("embed", model="my-model") as s:
    vectors = embed(texts)
    s.set_usage(input_tokens=1200, output_tokens=0)
```

Errors are recorded (`status="error"`) and re-raised unchanged.

```text
$ llmtrace report trace.jsonl
name      calls  errors  input_tokens  output_tokens  cost_usd  latency_ms_p50  latency_ms_p95
TOTAL        30       3          2658           4497  0.075429           30.18           46.45
answer       30       3          2658           4497  0.075429           30.18           46.45
```

(Output from `examples/demo.py`, which uses a fake model with simulated timeouts.)

Use `--json` for machine-readable output. Try it without any API key:
`python examples/demo.py && llmtrace report demo_trace.jsonl`.

## Design notes

- **No dependencies, no SDK imports**: usage extraction is duck-typed, so it keeps working across provider SDK upgrades.
- **Append-only JSONL**: one line per call, safe to tail, grep, load in pandas or ship elsewhere. Writes are lock-protected for threads.
- **Cost is an estimate**: the bundled prices are placeholders. Register your own with `register_price` or pass `pricing=` to `Tracer`. Unknown model or missing usage gives `cost_usd = None` rather than a wrong number.
- **Prefix matching**: a dated model id like `my-model-20250101` resolves to a `my-model` price.

## Limitations and next steps

- Streaming responses: set usage manually via `span.set_usage` once the stream ends.
- No nested span / parent-child tree yet.
- No OpenTelemetry exporter yet (a natural next step).

## Development

```bash
pip install -e ".[dev]"
ruff check .
pytest -q
```

## License

MIT
