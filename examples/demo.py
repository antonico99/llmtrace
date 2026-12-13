"""Runnable demo with a fake LLM, no API key needed.

    python examples/demo.py && llmtrace report demo_trace.jsonl
"""

import random
import time
from types import SimpleNamespace

from llmtrace import Price, Tracer

tracer = Tracer(
    path="demo_trace.jsonl",
    pricing={"demo-model": Price(input=3.0, output=15.0)},
    default_tags=["demo"],
)


@tracer.trace(name="answer", model="demo-model")
def fake_llm(prompt: str):
    time.sleep(random.uniform(0.01, 0.05))
    if random.random() < 0.1:
        raise TimeoutError("simulated provider timeout")
    n_in, n_out = len(prompt.split()) * 2, random.randint(50, 300)
    return SimpleNamespace(usage=SimpleNamespace(input_tokens=n_in, output_tokens=n_out))


for i in range(30):
    try:
        fake_llm(f"question number {i} " * random.randint(5, 40))
    except TimeoutError:
        pass

print("wrote demo_trace.jsonl")
