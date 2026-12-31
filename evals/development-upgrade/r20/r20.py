"""R20 portable three-arm trial runner. Run from a checkout, with outputs outside it."""
import argparse
import subprocess
import sys
import time
from pathlib import Path

import hosts
from paper import ROOT, TASKS, digest, prepare, save
from scoring import correction, grade, score


def attempt(out, config, row, prompt, retry=False):
    key = row["id"] + (".retry" if retry else "")
    start = time.monotonic_ns()
    try:
        raw, usage, status = hosts.request(config, row["model"], prompt)
        if not isinstance(raw, str):
            raise ValueError("missing text")
        data = raw.encode()
        error = None
    except (ValueError, RuntimeError, OSError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as exc:
        # Host exceptions may carry user data. Do not put their contents in the log.
        data, usage, status, error = b"", {}, "error", type(exc).__name__
        print("Host error:", key, error, file=sys.stderr)
    elapsed = time.monotonic_ns() - start
    (out / "answers" / (key + ".json")).write_bytes(data)
    save(out / "receipts" / (key + ".json"),
         dict(id=key, model=row["model"], prompt=digest(prompt.encode()), answer=digest(data),
              usage=usage, elapsed_ns=elapsed, status=status, error=error))
    return data.decode(), status


def run(out, plan):
    config = plan["config"]
    for row in plan["trials"]:
        prompt = (out / "papers" / (row["id"] + ".md")).read_bytes().decode()
        print(row["model"], row["task"], row["id"], flush=True)
        raw, status = attempt(out, config, row, prompt)
        if config["retry"]:
            next_prompt = correction(prompt, raw, grade(row["task"], raw, status))
            if next_prompt:
                attempt(out, config, row, next_prompt, retry=True)
    return score(out)


def select(args):
    if args.host == "command":
        if args.all or not args.program or not args.program.is_file():
            raise ValueError("command requires --models and --program pointing to a trusted executable")
        path = args.program.resolve()
        return args.models, dict(program=str(path), sha256=digest(path.read_bytes()))
    if args.program:
        raise ValueError("--program is only for command")
    if args.host == "codex" and not args.all:
        # Some CLI versions lack 'debug models'. Explicit identifiers remain usable.
        return args.models, dict(version=hosts.cli(["codex", "--version"]).strip())
    version, catalog = hosts.catalog(args.host)
    names = list(catalog) if args.all else args.models
    if set(names) - catalog.keys():
        raise ValueError("select installed local models from list")
    return names, dict(version=version, digests={name: catalog[name] for name in names})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    listing = modes.add_parser("list", help="discover locally available model identifiers without inference")
    listing.add_argument("--host", choices=("codex", "ollama"), required=True)
    manual = modes.add_parser("prepare", help="write anonymous Markdown packets for manual chats")
    auto = modes.add_parser("run", help="generate and score a new batch, may use subscription quota")
    for mode in (auto, manual):
        mode.add_argument("--out", type=Path, required=True)
        mode.add_argument("--tasks", nargs="+", choices=TASKS, default=list(TASKS))
        mode.add_argument("--repeats", type=int, default=1)
    manual.add_argument("--models", nargs="+", default=["m01"], help="distinct model aliases")
    auto.add_argument("--host", choices=("codex", "ollama", "command"), required=True)
    names = auto.add_mutually_exclusive_group(required=True)
    names.add_argument("--all", action="store_true")
    names.add_argument("--models", nargs="+")
    auto.add_argument("--program", type=Path, help="trusted local executable reading one prompt on stdin")
    auto.add_argument("--effort", help="fixed Codex reasoning setting, otherwise host default")
    auto.add_argument("--retry", action="store_true", help="allow one retry based only on public failures")
    modes.add_parser("score", help="regrade an existing directory offline").add_argument("out", type=Path)
    args = parser.parse_args(argv)
    if args.mode == "list":
        print(*hosts.catalog(args.host)[1], sep="\n")
        return 0
    if args.mode == "score":
        return score(args.out)
    if args.out.resolve().is_relative_to(ROOT) or args.out.exists():
        parser.error("choose a new --out directory outside the repository")
    if args.mode == "prepare":
        plan = prepare(args.out, args.models, args.tasks, args.repeats)
        print(len(plan["trials"]), "papers. Send one file per new chat. Keep plan.json private.")
        return 0
    if args.effort and args.host != "codex":
        parser.error("--effort is only for codex")
    models, environment = select(args)
    plan = prepare(args.out, models, args.tasks, args.repeats, args.host, args.retry, args.effort, environment)
    print(len(plan["trials"]), "trials,", len(plan["trials"]) * (1 + args.retry), "maximum calls")
    return run(args.out, plan)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RuntimeError,
            RecursionError, subprocess.SubprocessError) as error:
        sys.exit(f"R20: {error}")
