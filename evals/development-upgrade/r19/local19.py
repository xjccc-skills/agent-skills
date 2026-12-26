"""Run selected installed Ollama models locally or regrade an existing results directory."""
import argparse
import json
from pathlib import Path
import sys
import time

from engine19 import ARMS, OWNERS, HERE, check_model, host, sequence, trial
from check import grade_file
from replay19 import unique, validate, write
from totals19 import aggregate, audit


def unload(name):
    host.api("generate", dict(model=name, keep_alive=0, stream=False))
    for _ in range(30):
        if not host.api("ps")["models"]:
            return
        time.sleep(1)
    raise RuntimeError("model still loaded")


def installed():
    return [entry["name"] for entry in host.api("tags")["models"]]


def save(rows, file):
    with file.open("w", encoding="utf-8", newline="") as stream:
        write(rows, stream)


def report(records, output):
    grades = [validate(r) for r in records]
    save(grades, output / "summary.csv")
    totals = list(aggregate(list(audit(grades, records))))
    names = {r["tier"]: r["model"] for r in records}
    for row in totals:
        row["model"] = names.get(row["tier"], "all")
    save(totals, output / "totals.csv")
    for row in totals:
        print(row["model"], row["arm"], f'{row["fixed"]}/{row["runs"]}',
              f'{row["tokens"]} tokens', f'{row["seconds"]}s', flush=True)


def one_sheet(name, fingerprint, version, destination):
    """Use precisely the public Markdown. No schema, repair request or hidden feedback."""
    text = (HERE / "TRY.md").read_text(encoding="utf-8")
    body = dict(model=name, messages=[dict(role="user", content=text)],
                options=dict(host.OPTIONS, num_predict=3072), stream=False, keep_alive="20m")
    start = time.monotonic_ns()
    response = host.api("chat", body)
    elapsed = time.monotonic_ns() - start
    destination.mkdir()
    (destination / "receipt.json").write_text(host.encode(dict(
        version=version, digest=fingerprint, request=body, response=response, elapsed_ns=elapsed)), encoding="utf-8")
    if response["model"] != name or response["done"] is not True:
        raise ValueError("incomplete response")
    file = destination / "answer.json"
    content = response["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("expected text")
    file.write_text(content, encoding="utf-8")
    reason = response.get("done_reason")
    try:
        if reason != "stop":
            raise ValueError("incomplete generation")
        result = grade_file(file)
        error = ""
    except (OSError, ValueError, RecursionError) as exc:
        result = []
        error = str(exc)
    counts = [response.get(k) for k in ("prompt_eval_count", "eval_count")]
    tokens = sum(counts) if all(type(x) is int and x > 0 for x in counts) else ""
    return dict(model=name, folder=destination.name, tokens=tokens, seconds=f"{elapsed / 1e9:.3f}",
                complete=sum(r["fixed"] for r in result), missed=sum(r["missed"] for r in result) if result else "",
                A=result[0]["groups"] if result else "", B=result[1]["groups"] if result else "",
                invalid=error, rejected=" | ".join(r["rejected"] for r in result if r["rejected"]))


def execute(args):
    output = args.out
    output.mkdir(parents=True, exist_ok=False)
    version = host.api("version")["version"]
    if host.api("ps")["models"]:
        raise RuntimeError("start with an idle Ollama server to avoid changing an existing session")
    names = installed() if args.all else args.models
    if not names or len(names) != len(set(names)):
        raise ValueError("expected one or more distinct installed model names")
    records, skipped, sheets = [], [], []
    for i, name in enumerate(names):
        try:
            fingerprint = check_model(name)
            caps = host.api("show", dict(model=name)).get("capabilities")
            if caps is not None and "completion" not in caps:
                raise ValueError("not a completion model")
            if args.sheet:
                if host.api("ps")["models"]:
                    raise RuntimeError("busy runner")
                print(name, "TRY.md", flush=True)
                try:
                    sheets.append(one_sheet(name, fingerprint, version, output / f"m{i+1:02}"))
                    save(sheets, output / "sheet.csv")
                finally:
                    unload(name)
                continue
            for task in args.tasks:
                for rep in range(1, args.repeats + 1):
                    order = [a for a in sequence(task, i, rep) if a in args.arms]
                    for pos, arm in enumerate(order, 1):
                        if host.api("ps")["models"] or check_model(name) != fingerprint:
                            raise RuntimeError("busy runner or changed model")
                        print(name, task, rep, arm, flush=True)
                        try:
                            row = trial(task, arm, name, fingerprint, version)
                            row.update(tier=f"local-{i+1}", repeat=rep, position=pos)
                            with (output / "records.jsonl").open("a", encoding="utf-8") as f:
                                print(host.encode(row), file=f)
                            records.append(row)
                        finally:
                            unload(name)
        except (ValueError, RuntimeError, OSError, KeyError) as exc:
            skipped.append(dict(model=name, error=str(exc)))
            print("Incomplete:", name, exc, file=sys.stderr)
    (output / "errors.json").write_text(host.encode(skipped), encoding="utf-8")
    if records:
        report(records, output)
    return int(bool(skipped) or not (records or sheets))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="show exact installed names without generation")
    mode.add_argument("--models", nargs="+", help="exact names from --list")
    mode.add_argument("--all", action="store_true", help="try all installed local completion models")
    mode.add_argument("--replay", type=Path, help="offline verification of a previous records.jsonl")
    parser.add_argument("--sheet", action="store_true", help="send the exact TRY.md once per model")
    parser.add_argument("--tasks", nargs="+", choices=OWNERS, default=list(OWNERS))
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--out", type=Path, help="new directory outside the trial")
    args = parser.parse_args()
    if args.sheet and (args.replay or args.list or args.repeats != 1 or args.tasks != list(OWNERS) or args.arms != ARMS):
        parser.error("--sheet uses one fixed paper with --models or --all")
    if args.list:
        print(*installed(), sep="\n")
        return 0
    if not args.out or args.out.exists():
        parser.error("supply a new --out directory")
    if args.replay:
        records = [json.loads(s, object_pairs_hook=unique)
                   for s in args.replay.read_text(encoding="utf-8").splitlines()]
        if not records:
            parser.error("empty records file")
        args.out.mkdir(parents=True)
        report(records, args.out)
        return 0
    if (args.repeats < 1 or len(set(args.tasks)) != len(args.tasks)
            or len(set(args.arms)) != len(args.arms)):
        parser.error("choose distinct tasks and arms and positive repeats")
    return execute(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        sys.exit(f"R19: {exc}")
