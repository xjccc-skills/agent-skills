"""Offline self-check of curated v4 references/starters only, never submissions."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from workflow_eval import CASES, ROOT, SOURCE, PUBLIC, fixtures, _tests, regular_bytes
from prepare_three_arm import write_files
from mutation_eval import protocol, apply_mutation

RUN = """
import json, unittest
class Result(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.outcomes = {}
    def addSuccess(self, test):
        super().addSuccess(test)
        self.outcomes[test.id()] = 'pass'
    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.outcomes[test.id()] = 'fail'
    def addError(self, test, err):
        super().addError(test, err)
        self.outcomes[test.id()] = 'error'
    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.outcomes[test.id()] = 'skip'
result = Result()
suite = unittest.defaultTestLoader.loadTestsFromNames(__import__('sys').argv[1:])
suite.run(result)
print(json.dumps(result.outcomes))
"""


def run_curated(data, prefix, change=False):
    suites = ["test_public", "test_hidden"] + (["test_change"] if change else [])
    files = {name: data[prefix+"/"+name] for name in SOURCE}
    files["test_public.py"] = data["starter/test_public.py"]
    files["test_hidden.py"] = data["reviewer/test_hidden.py"]
    if change:
        files["test_change.py"] = data["reviewer/test_change.py"]
    with tempfile.TemporaryDirectory(prefix="workflow-v4-curated-") as directory:
        root = Path(directory)
        write_files(root, files)
        process = subprocess.run([sys.executable, "-B", "-c", RUN, *suites],
                                 cwd=root, text=True, capture_output=True, timeout=30, check=True)
    return json.loads(process.stdout)


def count(outcomes, suite, status):
    return sum(k.startswith(suite+".") and v == status for k, v in outcomes.items())


def verify():
    gates = json.loads(regular_bytes(ROOT, "reviewer-hard-gates.json"))
    report = {}
    for case in CASES:
        data = fixtures(ROOT, case)
        public = _tests(data, "starter/test_public.py")
        hidden = _tests(data, "reviewer/test_hidden.py")
        change = _tests(data, "reviewer/test_change.py")
        starter = run_curated(data, "starter")
        reference = run_curated(data, "reviewer/reference")
        maintained = run_curated(data, "reviewer/maintained", change=True)
        reference_with_change = run_curated(data, "reviewer/reference", change=True)
        if set(starter) != public | hidden or set(reference) != public | hidden:
            raise ValueError(f"{case}: initial test identities changed")
        if set(maintained) != public | hidden | change or set(reference_with_change) != set(maintained):
            raise ValueError(f"{case}: maintenance test identities changed")
        if any(starter[t] != "pass" for t in public):
            raise ValueError(f"{case}: starter should pass public tests")
        if sum(starter[t] == "fail" for t in hidden) < 2:
            raise ValueError(f"{case}: starter needs at least two real hidden assertion failures")
        if any(v != "pass" for v in reference.values()) or any(v != "pass" for v in maintained.values()):
            raise ValueError(f"{case}: reference/maintained oracle must pass all tests")
        if all(reference_with_change[t] == "pass" for t in change):
            raise ValueError(f"{case}: follow-up must require actual behavioral change")
        if not set(gates[case]).issubset({t.rsplit(".",1)[-1] for t in hidden}) or not set(
                gates["maintenance"][case]).issubset({t.rsplit(".",1)[-1] for t in change}):
            raise ValueError(f"{case}: invalid frozen gate names")
        key = json.loads(data["reviewer/review-key.json"])
        findings = key["findings"]
        if len(findings) < 2 or len({f["id"] for f in findings}) != len(findings):
            raise ValueError(f"{case}: invalid review key")
        mutants={}
        for mutation in protocol(ROOT)["cases"][case]:
            initial={name:data["reviewer/reference/"+name] for name in SOURCE}
            altered=apply_mutation(initial,mutation)
            altered_data={**data,**{"reviewer/reference/"+name:raw for name,raw in altered.items()}}
            outcomes=run_curated(altered_data,"reviewer/reference")
            witness=[v for k,v in outcomes.items() if k.endswith("."+mutation["witness"])]
            if witness!=["fail"] or any(outcomes[t]!="pass" for t in public):
                raise ValueError(f"{case}: mutation witness must fail and public tests pass: {mutation['id']} {witness}")
            mutants[mutation["id"]]=mutation["witness"]
        report[case] = {
            "starter_public": [count(starter, "test_public", "pass"), len(public)],
            "starter_hidden": [count(starter, "test_hidden", "pass"), len(hidden)],
            "starter_hidden_assertion_failures": count(starter, "test_hidden", "fail"),
            "reference": [len(reference), len(reference)],
            "maintained": [len(maintained), len(maintained)],
            "change_missing_from_reference": sum(reference_with_change[t] != "pass" for t in change),
            "review_findings": len(findings),
            "validated_mutation_witnesses": mutants,
        }
    print(json.dumps(report, indent=2))
    print("Curated self-check only; no model, participant output or real services executed.")


if __name__ == "__main__":
    verify()
