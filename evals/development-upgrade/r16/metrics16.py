"""Add counts, not percentages. Always use native nanoseconds for total elapsed time."""
import csv
import sys

from verify16 import HERE, MODELS, PINS, archive

MEASURES = ("fixed", "missed", "lost", "false_pass", "retried", "retry_fixed", "retries", "effective",
            "same", "calls", "inputs", "outputs", "tokens", "retry_tokens", "rejected", "invalid",
            "truncated", "suppressed", "builds", "test_inputs", "expressions", "branches", "carried")


def group(rows, tier, arm, sample, nanos):
    chosen = [r for r in rows if (tier == "all" or r["tier"] == tier) and r["arm"] == arm
              and (sample == "all" or r["sample"] == sample)]
    sums = {k: sum(int(r[k]) for r in chosen) for k in MEASURES}
    elapsed = sum(nanos[r["job"], arm] for r in chosen)
    return dict(tier=tier, arm=arm, sample=sample, tasks=len(chosen), **sums,
                seconds=f"{elapsed/1e9:.3f}", ineffective=sums["retries"]-sums["effective"])


if __name__ == "__main__":
    with (HERE / "summary.csv").open() as f:
        rows = list(csv.DictReader(f))
    nanos = {(str(r["job"]), r["arm"]): r["elapsed_ns"] for r in archive()}
    if len(rows) != len(nanos) or {(r["job"], r["arm"]) for r in rows} != nanos.keys():
        raise ValueError("incomplete summary")
    totals = [group(rows, tier, arm, sample, nanos) for sample in ("all", "main", "repair")
              for tier in [*MODELS, "all"] for arm in PINS]
    output = csv.DictWriter(sys.stdout, fieldnames=totals[0].keys(), lineterminator="\n")
    output.writeheader()
    output.writerows(totals)
