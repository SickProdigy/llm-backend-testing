"""Grade each generated function in an offline, resource-limited container."""

import argparse
import json
import subprocess
from pathlib import Path

CHECKS = """
cases = [
    ([], []),
    ([3, 1, 3, 2, 1], [3, 1, 2]),
    ([[1], [2], [1]], [[1], [2]]),
    (['x', [1], 'x', [], [1]], ['x', [1], []]),
]
for xs, expected in cases:
    before = repr(xs)
    actual = unique(xs)
    assert isinstance(actual, list) and actual == expected
    assert repr(xs) == before
"""


def grade(path):
    code = json.loads(path.read_text())["coding"]["answer"] or ""
    code = code.strip()
    if code.startswith(("```python\n", "```\n")) and code.endswith("```"):
        code = "\n".join(code.splitlines()[1:-1])
    result = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "-i",
            "--network",
            "none",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--user",
            "65534:65534",
            "--memory",
            "128m",
            "--pids-limit",
            "16",
            "--ulimit",
            "cpu=5:6",
            "python:3.12-slim-bookworm",
            "python",
            "-IB",
            "-",
        ],
        text=True,
        input=code + "\n" + CHECKS,
        capture_output=True,
        check=False,
    )
    print(path.name, "PASS" if result.returncode == 0 else "FAIL", result.returncode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, nargs="+")
    for path in parser.parse_args().results:
        grade(path)
