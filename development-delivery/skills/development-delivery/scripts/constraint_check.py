"""Measure a single Python expression against explicit delivery limits. Never execute it."""
import argparse
import ast
import json
import sys


def measure(source, *, characters, nodes):
    if any(type(v) is not int or v <= 0 for v in (characters, nodes)):
        raise ValueError("positive integer limits required")
    if type(source) is not str or not source.strip():
        return {"issue": "expression_field"}
    if len(source) > characters:
        return {"issue": "length_limit", "length": len(source), "limit": characters}
    if not source.isascii() or any(c in source for c in "\r\n#"):
        return {"issue": "expression_format"}
    try:
        tree = ast.parse(source.strip(" \t"), mode="eval")
    except (SyntaxError, ValueError, RecursionError):
        return {"issue": "expression_syntax"}
    size = sum(1 for _ in ast.walk(tree))
    return {"issue": "ast_limit" if size > nodes else "", "nodes": size, "limit": nodes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--characters", type=int, required=True)
    parser.add_argument("--nodes", type=int, required=True)
    args = parser.parse_args()
    if args.characters <= 0 or args.nodes <= 0:
        parser.error("supply positive limits from the task")
    source = sys.stdin.read(args.characters + 2).removesuffix("\n")
    report = measure(source, characters=args.characters, nodes=args.nodes)
    print(json.dumps(report))
    return int(bool(report["issue"]))


if __name__ == "__main__":
    sys.exit(main())
