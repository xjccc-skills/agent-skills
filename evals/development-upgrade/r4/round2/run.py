"""One independent local chat request using the frozen R4 text task and selected skill blobs."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import urllib.request
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import prepare

MODEL = "qwen2.5-coder:7b"
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 16384, "num_predict": 2048, "num_thread": 4}
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def prompt_for(task, arm):
    case = json.loads((HERE.parent / "cases.json").read_text(encoding="utf8"))[task]
    pins = json.loads((HERE / "pins.json").read_text(encoding="utf8"))[arm]
    guides = {}
    for name, oid in pins.items():
        if name == "development-team" and task != "T9":
            continue
        data = subprocess.check_output(
            ["git", "cat-file", "blob", oid], cwd=HERE,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""},
        )
        if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != oid:
            raise ValueError("Unexpected skill blob")
        guides[name] = data.decode()
    return prepare.instructions(task, case, guides, chat=True).rstrip("\n") + "\n"


def api(route, body=None):
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    request = urllib.request.Request("http://127.0.0.1:11434/api/" + route, data,
                                     {"Content-Type": "application/json"})
    with LOCAL.open(request, timeout=1800) as response:
        return json.load(response)


def messages_for(prompt, task, arm, follow_up):
    messages = [{"role": "user", "content": prompt}]
    if follow_up:
        rows = [json.loads(s) for s in (HERE / "first.jsonl").read_text(encoding="utf8").splitlines()]
        first, = [r for r in rows if r["task"] == task and r["arm"] == arm]
        if first["prompt_sha256"] != hashlib.sha256(prompt.encode()).hexdigest():
            raise ValueError("Prompt changed")
        messages.extend([{"role": "assistant", "content": first["receipt"]["message"]["content"]},
                         {"role": "user", "content": first["feedback"]}])
    return messages


def collect(task, arm, follow_up):
    prompt = prompt_for(task, arm)
    messages = messages_for(prompt, task, arm, follow_up)
    body = {"model": MODEL, "messages": messages, "stream": False,
            "options": OPTIONS, "keep_alive": 0}
    version = api("version")["version"]
    local = next(m for m in api("tags")["models"] if m["name"] == MODEL)
    if version != "0.12.11" or not local["digest"].startswith("dae161e27b0e"):
        raise ValueError("Unexpected runtime or model digest")
    started = time.monotonic_ns()
    receipt = api("chat", body)
    elapsed = time.monotonic_ns() - started
    return {"id": secrets.token_hex(5), "task": task, "arm": arm, "turn": int(follow_up),
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(), "options": OPTIONS,
            "version": version, "model": MODEL, "digest": local["digest"],
            "elapsed_ns": elapsed, "receipt": receipt}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("K2", "M7", "R6", "Q4", "T9"))
    parser.add_argument("arm", choices=("R3", "candidate"))
    parser.add_argument("--repair", action="store_true")
    args = parser.parse_args()
    row = collect(args.task, args.arm, args.repair)
    encoded = zlib.compress(json.dumps(row, ensure_ascii=False).encode())
    print("R4DATA " + base64.b64encode(encoded).decode(), flush=True)
