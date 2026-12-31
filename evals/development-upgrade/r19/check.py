"""Grade eight untrusted function bodies. Never execute a model-supplied command."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys
import tempfile

from station import OWNERS, probes
from workspace19 import Project, normalize
from accept19 import score
from evidence_gate import unique


def grade_file(file, *, allow_fence=False):
    if file.stat().st_size > 65536:
        raise ValueError("answer too large")
    text = file.read_text(encoding="utf-8-sig")
    fence = re.fullmatch(r"\s*```(?:json)?[ \t]*\n(.+?)\n```\s*", text, flags=re.DOTALL | re.IGNORECASE)
    if fence and not allow_fence:
        raise ValueError("Markdown fence around JSON (use --allow-fence for separate diagnostics)")
    answer = json.loads(fence[1] if fence else text, object_pairs_hook=unique)
    keys = {k for names in OWNERS.values() for k in names}
    if not isinstance(answer, dict) or set(answer) != keys:
        raise ValueError("expected exactly eight fields")
    rows = []
    for task, owners in OWNERS.items():
        errors = []
        with tempfile.TemporaryDirectory() as tmp:
            project = Project(Path(tmp))
            tests = probes(task)
            for k in owners:
                before = project.files(task)[k]
                try:
                    if not isinstance(answer[k], str):
                        raise ValueError("expected source text")
                    project.write({k: normalize(k, answer[k])[0]})
                    project.check([r for r in tests if r[0] == k])
                except ValueError as exc:
                    project.write({k: before})
                    errors.append(f"{k} ({exc})")
            groups = score(project, task)
            try:
                passed = all(x["passed"] for x in project.check(tests))
            except ValueError:
                passed = False
            rows.append(dict(answer=file.name, task=task, unwrapped=int(bool(fence)), groups=groups, missed=groups.count("0"),
                             fixed=int(not errors and passed and groups == "11111"),
                             public_pass=int(passed), rejected=" | ".join(errors)))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-fence", action="store_true", help="diagnostic only, accept one JSON code block")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    writer = csv.DictWriter(sys.stdout, fieldnames=("answer", "task", "unwrapped", "groups", "missed",
                                                    "fixed", "public_pass", "rejected"), lineterminator="\n")
    writer.writeheader()
    invalid = False
    for file in args.files:
        try:
            writer.writerows(grade_file(file, allow_fence=args.allow_fence))
        except (OSError, ValueError, RecursionError) as exc:
            invalid = True
            writer.writerow(dict(answer=file.name, task="invalid", rejected=str(exc)))
    sys.exit(int(invalid))
