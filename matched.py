"""Compare raw generation on isolated single-slot llama.cpp and Ollama containers."""

import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path

from conversation import call


def ollama(container, body):
    # The server image supplies Bash but no HTTP client.
    payload = json.dumps(body)
    request = (
        "POST /api/generate HTTP/1.0\r\nHost: localhost\r\nContent-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\n\r\n{payload}"
    )
    reply = subprocess.check_output(
        [
            "docker",
            "exec",
            "-i",
            container,
            "bash",
            "-c",
            "exec 3<>/dev/tcp/127.0.0.1/11434 && cat >&3 && cat <&3",
        ],
        input=request.encode(),
        timeout=180,
    )
    data = json.loads(reply.split(b"\r\n\r\n", 1)[1])
    if "error" in data:
        raise RuntimeError(data["error"])
    return data


def run(backend, container, output):
    samples = []
    for i in range(4):
        prompt = f"{i} Python exercise. List integers from 1 to 999.\nvalues = [1,"
        start = time.monotonic()
        if backend == "ollama":
            data = ollama(
                container,
                dict(
                    model="llama3.2",
                    raw=True,
                    stream=False,
                    prompt=prompt,
                    options=dict(
                        num_ctx=4096,
                        num_predict=64,
                        temperature=0,
                        seed=4271,
                        num_thread=6,
                    ),
                ),
            )
            count = data["eval_count"]
            speed = count * 1e9 / data["eval_duration"]
            prompt_count = data["prompt_eval_count"]
            content = data["response"]
        else:
            data = call(
                container,
                "completion",
                dict(
                    prompt=prompt,
                    cache_prompt=False,
                    n_predict=64,
                    temperature=0,
                    seed=4271,
                ),
            )
            stats = data["timings"]
            count = stats["predicted_n"]
            speed = stats["predicted_per_second"]
            prompt_count = stats["prompt_n"]
            content = data["content"]
        row = dict(
            index=i,
            warmup=i == 0,
            seconds=round(time.monotonic() - start, 3),
            prompt_tokens=prompt_count,
            generated=count,
            tokens_per_second=round(speed, 3),
            output_sha256=hashlib.sha256(content.encode()).hexdigest(),
        )
        print(row, flush=True)
        samples.append(row)
    with output.open("x") as target:
        json.dump(dict(backend=backend, samples=samples), target, indent=2)
        target.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", choices=["ollama", "llama.cpp"])
    parser.add_argument("container")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file")
    run(args.backend, args.container, args.output)
