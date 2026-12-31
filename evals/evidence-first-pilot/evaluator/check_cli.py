#!/usr/bin/env python3
"""Evaluator-only CLI checks. Run on a disposable, host-isolated candidate."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

GOOD = "name,cents\n 张三 ,3\n甲,0\n"
BAD = "name,cents\n张三,3\n甲,bad\n"
EXPECTED = '{"rows":[{"name":"张三","cents":3},{"name":"甲","cents":0}]}\n'.encode("utf-8")
OLD = b"older valid output\n"
SENTINEL = b"untouched\x00\xff"


def exercise(candidate, scenario):
    with tempfile.TemporaryDirectory(prefix="report-oracle-") as d:
        root = Path(d)
        source = root / "input.csv"
        output = root / "output.json"
        sentinel = root / "sentinel.bin"
        sentinel.write_bytes(SENTINEL)

        def run():
            return subprocess.run(
                [sys.executable, "-B", "-m", "report_export", str(source), str(output)],
                cwd=candidate, capture_output=True, timeout=15, check=False,
            )

        def layout(*names):
            return (
                sorted(p.name for p in root.iterdir()) == sorted(names)
                and sentinel.is_file()
                and not sentinel.is_symlink()
                and sentinel.read_bytes() == SENTINEL
            )

        def output_is(data):
            return output.is_file() and not output.is_symlink() and output.read_bytes() == data

        def normal():
            return run().returncode == 0 and output_is(EXPECTED) and layout("input.csv", "output.json", "sentinel.bin")

        if scenario in ("valid_exact_bytes_unicode_order", "repeat_success"):
            source.write_text(GOOD, encoding="utf-8")
            first = normal()
            return first if scenario == "valid_exact_bytes_unicode_order" else first and normal()
        if scenario == "mid_row_failure_preserves_previous":
            output.write_bytes(OLD)
            source.write_text(BAD, encoding="utf-8")
            return run().returncode != 0 and output_is(OLD) and layout("input.csv", "output.json", "sentinel.bin")
        if scenario == "first_failure_no_output_or_temp":
            source.write_text(BAD, encoding="utf-8")
            return run().returncode != 0 and not output.exists() and layout("input.csv", "sentinel.bin")
        if scenario == "recovery_with_valid_input":
            source.write_text(BAD, encoding="utf-8")
            failed = run().returncode != 0
            source.write_text(GOOD, encoding="utf-8")
            return failed and normal()
        if scenario == "missing_source_preserves_previous":
            output.write_bytes(OLD)
            return run().returncode != 0 and output_is(OLD) and layout("output.json", "sentinel.bin")
        if scenario == "destination_directory_remains":
            output.mkdir()
            source.write_text(GOOD, encoding="utf-8")
            return run().returncode != 0 and output.is_dir() and not output.is_symlink() and not list(output.iterdir()) and layout("input.csv", "output.json", "sentinel.bin")
        raise ValueError("unknown gate")


GATES = (
    "valid_exact_bytes_unicode_order",
    "repeat_success",
    "mid_row_failure_preserves_previous",
    "first_failure_no_output_or_temp",
    "recovery_with_valid_input",
    "missing_source_preserves_previous",
    "destination_directory_remains",
)


def evaluate(candidate):
    results = {}
    for gate in GATES:
        try:
            results[gate] = bool(exercise(candidate, gate))
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(f"{gate}: {type(exc).__name__}", file=sys.stderr)
            results[gate] = False
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("candidate", type=Path)
    a = p.parse_args()
    result = evaluate(a.candidate.resolve())
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    raise SystemExit(0 if all(result.values()) else 1)
