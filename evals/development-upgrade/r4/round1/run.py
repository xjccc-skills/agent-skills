"""Collect R4 text-only receipts from a preloaded local Ollama model. No tools or code execution."""
import argparse
import base64
import hashlib
import itertools
import json
from pathlib import Path
import secrets
import time
import urllib.request
import zlib

MODEL = "qwen2.5-coder:1.5b"
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 16384, "num_predict": 2048, "num_thread": 4}
TASKS = ("K2", "M7", "R6", "Q4", "T9")
ORDERS = list(itertools.permutations(("空白", "R2", "R3")))
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def api(route, body=None):
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    request = urllib.request.Request("http://127.0.0.1:11434/api/" + route, data,
                                     {"Content-Type": "application/json"})
    with LOCAL.open(request, timeout=900) as response:
        return json.load(response)


def collect(bundle, code, arm, history):
    prompt = (bundle / "sessions" / code / arm / "chat.txt").read_bytes()
    messages = [{"role": "user", "content": prompt.decode()}]
    for item in history:
        messages.extend([{"role": "assistant", "content": item["answer"]},
                         {"role": "user", "content": item["feedback"]}])
    body = {"model": MODEL, "messages": messages, "stream": False,
            "options": OPTIONS, "keep_alive": 0}
    meta = {"id": secrets.token_hex(5), "task": code, "arm": arm, "turn": len(history),
            "prompt_sha256": hashlib.sha256(prompt).hexdigest(), "options": OPTIONS,
            "version": api("version")["version"], "model": MODEL}
    local = next(m for m in api("tags")["models"] if m["name"] == MODEL)
    if not local["digest"].startswith("d7372fd82851"):
        raise ValueError("unexpected local model digest")
    meta["digest"] = local["digest"]
    started = time.monotonic_ns()
    try:
        receipt = api("chat", body)
        meta["elapsed_ns"] = time.monotonic_ns() - started
        meta["receipt"] = receipt
    except (OSError, ValueError) as exc:
        meta["elapsed_ns"] = time.monotonic_ns() - started
        meta["failure"] = str(exc)
    return meta


def follow_ups(archive):
    histories = {task: {} for task in TASKS}
    for line in archive.read_text(encoding="utf8").splitlines():
        record = json.loads(line)
        if "feedback" in record:
            histories[record["task"]][record["arm"]] = [{
                "answer": record["receipt"]["message"]["content"],
                "feedback": record["feedback"],
            }]
    return histories


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("--history", type=Path, help="Locked first-turn JSONL including feedback")
    args = parser.parse_args()
    histories = follow_ups(args.history) if args.history else None
    for group in ORDERS[TASKS.index(args.task)]:
        if histories is not None and group not in histories[args.task]:
            continue
        past = histories[args.task][group] if histories is not None else []
        row = collect(args.bundle, args.task, group, past)
        encoded = zlib.compress(json.dumps(row, ensure_ascii=False).encode())
        print("R4DATA " + base64.b64encode(encoded).decode(), flush=True)
