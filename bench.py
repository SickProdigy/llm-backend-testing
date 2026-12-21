"""Measure sequential inference requests on an idle llama.cpp Docker service."""
import argparse
import json
import statistics
import subprocess
import time
from pathlib import Path

PROMPT = """# Python test fixture
def select_jobs(jobs, limit=3):
    return list(jobs)[:limit]

""" + "".join(f"assert select_jobs([{i}, {i}, 1], 2) == [{i}, {i}]\n" for i in range(12)) + """
# List the integers from 1 to 1000 in ascending order
values = [1,"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", default="llama-cpp")
    parser.add_argument("--port", type=int, default=11430)
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--changed", action="store_true",
                        help="Prime the slot with a different final line before measuring reuse")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.pairs < 1 or args.output.exists():
        parser.error("Choose a positive pair count and a new output file")

    def execute(*command, data=None):
        return subprocess.check_output(
            ["docker", "exec", "-i", args.container, *command],
            text=True, input=data, timeout=185
        ).strip()

    def request(path, body=None):
        url = f"http://127.0.0.1:{args.port}/{path}"
        command = ["curl", "-fsS", "--max-time", "180", url]
        if body is None:
            return json.loads(execute(*command))
        return json.loads(execute(*command, "-H", "Content-Type: application/json",
                                  "--data-binary", "@-", data=json.dumps(body)))

    def read_bytes():
        stats = execute("cat", "/sys/fs/cgroup/io.stat")
        return sum(int(field.split("=")[1]) for field in stats.split()
                   if field.startswith("rbytes="))

    props = request("props")
    rows = []
    settings = dict(prompt=PROMPT, n_predict=32, seed=4271, temperature=0)
    report = dict(model=props["model_alias"], build=props["build_info"],
                  context=props["default_generation_settings"]["n_ctx"],
                  settings=settings, observations=rows)
    def require_idle():
        slots = request("slots")
        if len(slots) != 1 or slots[0]["is_processing"]:
            raise SystemExit("Requires one idle slot")

    if args.changed:
        report["prime"] = dict(settings, prompt=PROMPT.rsplit("\n", 1)[0] + "\nprevious = [1,",
                               n_predict=1, cache_prompt=False)
    for pair in range(1, args.pairs + 1):
        for reuse in (False, True):
            require_idle()
            if reuse and args.changed:
                request("completion", report["prime"])
                require_idle()
            before = read_bytes()
            start = time.monotonic()
            reply = request("completion", {**settings, "cache_prompt": reuse})
            elapsed = time.monotonic() - start
            timings = reply["timings"]
            if timings["predicted_n"] != settings["n_predict"]:
                raise SystemExit("Incomplete generation")
            row = dict(pair=pair, cache_prompt=reuse, seconds=round(elapsed, 3),
                       read_bytes=read_bytes() - before, **timings)
            print(pair, reuse, row["seconds"], row["cache_n"], row["prompt_n"], flush=True)
            rows.append(row)
    with args.output.open("x") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    for reuse in (False, True):
        samples = [r for r in rows if r["cache_prompt"] == reuse]
        for key in ("seconds", "prompt_ms", "predicted_per_second"):
            print(reuse, key, round(statistics.median(r[key] for r in samples), 2))


if __name__ == "__main__":
    main()
