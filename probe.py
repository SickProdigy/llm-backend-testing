"""Probe a single idle llama.cpp test container for generation and coding behavior."""

import argparse
import json
import time
from pathlib import Path

from conversation import call

TASK = """Write a Python function unique(xs) that returns a list of the first occurrences in order. Inputs can include unhashable lists. Preserve the input. Reply only with the function definition, no markdown or examples."""
PREFIX = "Return a Python list with the integers 1 to 1000.\nvalues = [1,"


def recall(container, context):
    """Put a target near the start of a synthetic repository inventory."""

    def tokenize(text):
        return call(container, "tokenize", dict(content=text, add_special=False))[
            "tokens"
        ]

    prefix = tokenize(
        "Read this inventory and remember the CI job codes.\nworker_limit.py: ZEBRA-7492\n"
    )
    inventory = tokenize(
        "".join(f"module_{i}.py: TEST-{i * 37}\n" for i in range(13000))
    )
    suffix = tokenize(
        "\nReturn only the CI job code for worker_limit.py.\nworker_limit.py:"
    )
    target = context - 1024
    tokens = prefix + inventory[: target - len(prefix) - len(suffix)] + suffix
    if len(tokens) != target:
        raise ValueError("Inventory too short")
    started = time.monotonic()
    reply = call(
        container,
        "completion",
        dict(prompt=tokens, n_predict=16, temperature=0, seed=4271, cache_prompt=False),
        timeout=2400,
    )
    return dict(
        input_tokens=len(tokens),
        seconds=round(time.monotonic() - started, 3),
        text=reply["content"],
        found="ZEBRA-7492" in reply["content"],
        timings=reply["timings"],
    )


def probe(container):
    props = call(container, "props")
    result = dict(
        model=props["model_alias"],
        build=props["build_info"],
        context=props["default_generation_settings"]["n_ctx"],
        generation=[],
    )
    for _ in range(3):
        started = time.monotonic()
        reply = call(
            container,
            "completion",
            dict(
                prompt=PREFIX,
                n_predict=128,
                temperature=0,
                seed=4271,
                cache_prompt=False,
                ignore_eos=True,
            ),
        )
        result["generation"].append(
            dict(seconds=round(time.monotonic() - started, 3), **reply["timings"])
        )
        print(result["generation"][-1], flush=True)
    started = time.monotonic()
    reply = call(
        container,
        "v1/chat/completions",
        dict(
            model=result["model"],
            messages=[dict(role="user", content=TASK)],
            temperature=0,
            seed=4271,
            max_tokens=768,
        ),
    )
    answer = reply["choices"][0]
    result["coding"] = dict(
        seconds=round(time.monotonic() - started, 3),
        usage=reply["usage"],
        finish=answer["finish_reason"],
        answer=answer["message"]["content"],
        reasoning_chars=len(answer["message"].get("reasoning_content") or ""),
    )
    print(result["coding"], flush=True)
    if result["context"] > 65536:
        result["recall"] = recall(container, result["context"])
        print(result["recall"], flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("container")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file")
    data = probe(args.container)
    with args.output.open("x") as target:
        json.dump(data, target, indent=2)
        target.write("\n")
