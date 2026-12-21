"""Compare a growing raw transcript with full recomputation."""

import argparse
import json
import subprocess
import time
from pathlib import Path


def call(container, path, body=None, *, timeout=180):
    command = [
        "docker",
        "exec",
        "-i",
        container,
        "curl",
        "-fsS",
        "--max-time",
        str(timeout),
        "http://127.0.0.1:11430/" + path,
    ]
    if body:
        command.extend(["-H", "Content-Type: application/json", "--data-binary", "@-"])
    return json.loads(
        subprocess.check_output(command, input=json.dumps(body), text=True)
    )


def run(container, output):
    props = call(container, "props")
    transcript = "User: Review this test inventory.\n" + "".join(
        f"test_{i}: assert limit([{i}, 3, 4], 2) == [{i}, 3]\n" for i in range(64)
    )
    rows = []
    for turn in range(4):
        transcript += f"User: List 100 consecutive numbers starting at {turn}.\nAssistant: {turn},"
        for reuse in (True, False):
            slots = call(container, "slots")
            if len(slots) != 1 or slots[0]["is_processing"]:
                raise RuntimeError("One idle slot required")
            start = time.monotonic()
            response = call(
                container,
                "completion",
                dict(
                    prompt=transcript,
                    n_predict=32,
                    ignore_eos=True,
                    temperature=0,
                    seed=4271,
                    cache_prompt=reuse,
                ),
            )
            elapsed = time.monotonic() - start
            stats = response["timings"]
            if stats["predicted_n"] != 32:
                raise RuntimeError("Short completion")
            rows.append(
                dict(turn=turn, reuse=reuse, seconds=round(elapsed, 3), **stats)
            )
            print(
                turn,
                reuse,
                round(elapsed, 2),
                stats["cache_n"],
                stats["prompt_n"],
                flush=True,
            )
        transcript += response["content"] + "\n"
    with output.open("x") as target:
        json.dump(
            dict(
                model=props["model_alias"],
                build=props["build_info"],
                context=props["default_generation_settings"]["n_ctx"],
                observations=rows,
            ),
            target,
            indent=2,
        )
        target.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("container")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file")
    run(args.container, args.output)
