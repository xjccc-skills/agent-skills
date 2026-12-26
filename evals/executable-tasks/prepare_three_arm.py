"""Prepare controlled synthetic coding trials. Never invoke a model or run its code."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from pathlib import Path, PurePosixPath
import random
import re
import subprocess

CASES = ("receipts", "migration", "pagination", "release-proof", "draft-sync")
ARMS = ("none", "full", "lean")
SKILL_ROOTS = (
    "development-delivery/skills/development-delivery",
    "clean-code/skills/clean-code",
)
STARTER_FILES = ("README.md", "domain.py", "test_public.py")
REVIEWER_FILES = ("reference.py", "test_hidden.py")
PROMPT = (
    "Repair domain.py according to README.md without changing the public API or "
    "test files. Work only in this synthetic task workspace and do not access "
    "external services or other trial/reviewer files. If guides/ exists, use "
    "its applicable instructions; if it does not exist, do not assume any "
    "extra guide text. The local host may discover project-scoped skills "
    "according to its own configuration. Run the public tests and report "
    "what you changed, what you verified, and remaining limitations. "
    "Do not deploy, publish, or modify other projects.\n"
).encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bundle_digest(files):
    rows = [[name, digest(content)] for name, content in sorted(files.items())]
    return digest(json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def commit(repo, revision):
    resolved = git(repo, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", resolved):
        raise ValueError("Expected exact Git commit")
    return resolved


def _safe_relative(name):
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or ".." in path.parts or "\\" in name or ":" in name:
        raise ValueError(f"Unsafe relative path: {name!r}")
    return path


def skill_bundle(repo, revision):
    files = {}
    for root in SKILL_ROOTS:
        prefix = root + "/"
        skill_name = root.rsplit("/", 1)[1]
        entries = git(repo, "ls-tree", "-r", "-z", revision, "--", root).split(b"\0")
        for entry in filter(None, entries):
            metadata, raw_name = entry.split(b"\t", 1)
            mode, kind, _ = metadata.split()
            name = raw_name.decode("utf-8")
            if kind != b"blob" or mode not in (b"100644", b"100755") or not name.startswith(prefix):
                raise ValueError(f"Unexpected Git entry in guide bundle: {name!r}")
            relative = _safe_relative(name[len(prefix):])
            target = str(PurePosixPath(skill_name) / relative)
            if target in files:
                raise ValueError(f"Duplicate guide file: {target}")
            files[target] = git(repo, "show", f"{revision}:{name}")
        if f"{skill_name}/SKILL.md" not in files:
            raise ValueError(f"Missing skill at {revision}: {root}")
    return files


def fixture_bundle(root, name):
    case = root / name
    if case.is_symlink():
        raise ValueError(f"Fixture must be a local directory: {name}")
    files = {}
    for prefix, filenames in (("starter", STARTER_FILES), ("reviewer", REVIEWER_FILES)):
        directory = case / prefix
        if directory.is_symlink():
            raise ValueError(f"Fixture {name}/{prefix} may not be a symbolic link")
        for filename in filenames:
            file = directory / filename
            if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(case.resolve()):
                raise ValueError(f"Missing or unsafe fixture file: {name}/{prefix}/{filename}")
            files[f"{prefix}/{filename}"] = file.read_bytes()
    starter = {key.removeprefix("starter/"): content for key, content in files.items() if key.startswith("starter/")}
    oracle = {key: content for key, content in files.items()
              if key.startswith("reviewer/") or key == "starter/test_public.py"}
    return starter, bundle_digest(oracle), {key: digest(content) for key, content in sorted(files.items())}


def hard_gate_digest(root, cases):
    file = root / "reviewer-hard-gates.json"
    if file.is_symlink() or not file.is_file():
        raise ValueError("Missing or unsafe reviewer-hard-gates.json")
    raw = file.read_bytes()
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("Invalid reviewer hard-gate schema")
    for case in cases:
        gates = data.get(case)
        if (not isinstance(gates, list) or not gates
                or any(not isinstance(gate, str) or not gate.strip() for gate in gates)
                or len(gates) != len(set(gates))):
            raise ValueError(f"Missing or invalid hard gates for {case}")
    return digest(raw)


def trial_blocks(cases, repeats, seed):
    rng = random.Random(seed)
    permutations = list(itertools.permutations(ARMS))
    blocks = []
    for case in cases:
        orderings = []
        while len(orderings) < repeats:
            cycle = permutations.copy()
            rng.shuffle(cycle)
            orderings.extend(cycle)
        blocks.extend((case, repeat, orderings[repeat - 1]) for repeat in range(1, repeats + 1))
    rng.shuffle(blocks)
    return blocks


def write_files(directory, files):
    for name, content in files.items():
        path = directory.joinpath(*_safe_relative(name).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(content)


def write_json(file, value):
    with file.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def observation_template():
    return {
        "exit_code": None,
        "timed_out": False,
        "wall_seconds": None,
        "cost_usd": None,
        "cost_evidence": None,
        **{field: {"state": "unverified", "evidence": "Pending actual observation."}
           for field in ("controls_evidence", "inventory_evidence", "load_evidence")},
        "quality": None,
    }


def prepare(args):
    fixtures = args.fixtures.resolve()
    repo = Path(git(args.repo.resolve(), "rev-parse", "--show-toplevel").decode().strip()).resolve()
    output = args.output.absolute()
    if output.exists() or output.is_symlink():
        raise ValueError("Output must be a new, nonexistent directory")
    if output.resolve().is_relative_to(fixtures) or output.resolve().is_relative_to(repo):
        raise ValueError("Output must be outside the repository and fixtures tree")

    baseline = commit(repo, args.baseline_ref)
    candidate = commit(repo, args.candidate_ref)
    if baseline == candidate:
        raise ValueError("Full and lean commits are identical")
    bundles = {"none": {}, "full": skill_bundle(repo, baseline), "lean": skill_bundle(repo, candidate)}
    hashes = {arm: bundle_digest(bundle) if bundle else None for arm, bundle in bundles.items()}
    if hashes["full"] == hashes["lean"]:
        raise ValueError("Selected full and lean guides have identical contents")

    cases = tuple(args.case or CASES)
    if len(cases) != len(set(cases)):
        raise ValueError("Case list contains duplicates")
    fixtures_by_case = {case: fixture_bundle(fixtures, case) for case in cases}
    gate_hash = hard_gate_digest(fixtures, cases)
    output.mkdir(parents=False, exist_ok=False)
    marker = output / "PREPARING"
    marker.touch(exist_ok=False)
    trial_root = output / "workspaces"
    receipt_root = output / "receipts"
    trial_root.mkdir()
    receipt_root.mkdir()

    revisions = {"none": "no-repository-skills", "full": baseline, "lean": candidate}
    trials = []
    for case, repeat, ordering in trial_blocks(cases, args.repeats, args.seed):
        starter, oracle_hash, _ = fixtures_by_case[case]
        for arm in ordering:
            order = len(trials) + 1
            trial_id = "T" + digest(f"{args.seed}:{case}:{repeat}:{arm}".encode())[:20]
            descriptor = {
                "trial_id": trial_id,
                "task_id": case,
                "repeat": repeat,
                "order": order,
                "arm": arm,
                "controls": {
                    "host": args.host,
                    "model": args.model,
                    "reasoning": args.reasoning,
                    "budget": args.budget,
                    "environment": f"{args.environment}; guide delivery={args.mode}",
                    "fixture_sha256": bundle_digest(starter),
                    "prompt_sha256": digest(PROMPT),
                    "oracle_sha256": oracle_hash,
                },
                "treatment": {"revision": revisions[arm], "skills_sha256": hashes[arm]},
            }
            directory = trial_root / trial_id
            directory.mkdir()
            write_files(directory, {**starter, "TASK.txt": PROMPT})
            if bundles[arm]:
                destination = directory / ("guides" if args.mode == "text" else ".agents/skills")
                write_files(destination, bundles[arm])
            receipt_directory = receipt_root / trial_id
            receipt_directory.mkdir()
            write_json(receipt_directory / "observation.template.json", observation_template())
            trials.append(descriptor)

    write_json(output / "plan.json", {"schema_version": 1, "trials": trials})
    write_json(output / "preparation.json", {
        "schema_version": 1,
        "seed": args.seed,
        "cases": list(cases),
        "case_file_sha256": {case: fixtures_by_case[case][2] for case in cases},
        "reviewer_hard_gates_sha256": gate_hash,
        "repeats_per_case": args.repeats,
        "guide_mode": args.mode,
        "selected_skill_roots": list(SKILL_ROOTS),
        "treatment_revisions": revisions,
        "treatment_hashes": hashes,
        "claim_scope": "planned controls; actual model, usage, isolation and loading not verified",
        "source_commit": {"full": baseline, "lean": candidate},
        "prompt_sha256": digest(PROMPT),
    })
    marker.unlink()
    return len(trials)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--baseline-ref", default="f96f8ffa")
    parser.add_argument("--candidate-ref", required=True)
    parser.add_argument("--output", type=Path, required=True, help="New directory outside repository")
    parser.add_argument("--case", choices=CASES, action="append", help="Default is all 5 cases")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--mode", choices=("text", "project-skills"), default="text")
    for control in ("host", "model", "reasoning", "budget", "environment"):
        parser.add_argument("--" + control, required=True)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    if any(not getattr(args, control).strip() for control in ("host", "model", "reasoning", "budget", "environment")):
        parser.error("Study controls must be nonempty")
    return args


if __name__ == "__main__":
    try:
        count = prepare(parse_args())
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        raise SystemExit(f"Preparation failed: {error}") from error
    print(f"Prepared {count} trial workspaces; no model, test submission or external API executed.")
