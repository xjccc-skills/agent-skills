"""Post-trial accounting only. No changes to the prompts, scores or costs."""
from replay import REPAIRS, archive, write
from bounded_repair import retry_examples
from patch_feedback import contrast
from evidence_gate import canonical


def diagnose(run):
    before = run["initial"]
    for number, turn in enumerate(run["turns"], 1):
        if number > 1 or run["task"] in REPAIRS:
            for stage in turn["stages"]:
                for owner in stage["owners"]:
                    cases = [r for r in before if r["target"] == owner]
                    original, amended = contrast(cases), retry_examples(cases)
                    if original != amended:
                        assert original == amended[:-1]
                        yield dict(tier=run["tier"], arm=run["arm"], task=run["task"], order=run["order"],
                                   job=run["job"], turn=number, owner=owner, extra=canonical(amended[-1]))
        before = turn["receipts"]


if __name__ == "__main__":
    write([r for run in archive() for r in diagnose(run)])
