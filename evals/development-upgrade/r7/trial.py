"""Cold contexts, fixed file tools and project-controlled tests. No scoring access."""
import argparse
from functools import partial
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time

from fixtures import ROOT, TASKS, READER, plan, observe
from repair_loop import run

WEIGHTS = "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046"
PINS = {
    "r6": ["03e7ecedc8b23f3e59d228ac68d91d226f602b11", "a7a15897770de9db01ea3e30d86e78f904929d82",
           "193823f01f0c97ece09fd0beca563541bc3dccaf"],
    "r7": ["d2db0521eb5d9aa4e122b6442a6ca6f892bfe1c6", "14efdba60b53a7ff608d9054630d08e53ff07c8c",
           "575fc846a815fb887b0251dc37c5485661ef07c7"],
}
SETTINGS = dict(n_ctx=4096, n_threads=6, n_threads_batch=6, seed=42, verbose=False)
OPTIONS = dict(temperature=0, max_tokens=128, stop=["\n", "<|im_end|>"])


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def guide(task, arm):
    return "\n".join(subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
                     for oid in PINS[arm][:3 if task == "T" else 2])


def ask(model, prompt, calls, replay):
    text = ("<|im_start|>system\nYou are a coding assistant.<|im_end|>\n<|im_start|>user\n" + prompt +
            "\n通过文件工具写入一行 Python 表达式。支持变量、常量、字典、下标、比较、布尔运算、整数加减乘、"
            "条件表达式。只输出表达式，禁止函数调用、赋值和说明。宿主负责运行测试。<|im_end|>\n"
            "<|im_start|>assistant\n```python\n")
    request = hashlib.sha256(text.encode()).hexdigest()
    if replay is None:
        model.reset()
        response = model(text, **OPTIONS)
        record = dict(request=request, text=response["choices"][0]["text"],
                      finish=response["choices"][0]["finish_reason"], usage=response["usage"])
    else:
        record = next(replay)
        if record["request"] != request:
            raise ValueError("prompt changed")
    calls.append(record)
    return record["text"]


def trial(model, task, arm, replay=None):
    goal, initial, _, _ = TASKS[task]
    docs = guide(task, arm)
    rules = plan(task, arm == "r7")
    calls, versions = [], []
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        for name, source in initial.items():
            (folder / name).write_text(source)

        def edit(errors):
            # Both arms receive the first failing example for each affected target.
            first = {}
            for key, error in errors.items():
                first.setdefault(key.split("/")[0], error)
            feedback = "\n上次未通过，请修复。" + encode(first) if first else ""
            for i, name in enumerate(initial):
                path = folder / name
                job = READER if i else docs + "\n任务：" + goal
                prompt = f"{job}\n当前 {name} 文件内容：{path.read_text()}" + feedback
                path.write_text(ask(model, prompt, calls, replay))
            versions.append({name: (folder / name).read_text() for name in initial})

        start = time.monotonic_ns()
        edit({})
        outcome = run(folder, rules, partial(observe, folder, task), edit, retries=1)
        elapsed = time.monotonic_ns() - start
    return dict(task=task, arm=arm, calls=calls, elapsed_ns=elapsed, versions=versions,
                checks=[entry["report"]["checks"] for entry in outcome["history"]])


def order():
    for i, task in enumerate(TASKS):
        for arm in (("r6", "r7") if i % 2 == 0 else ("r7", "r6")):
            yield task, arm


if __name__ == "__main__":
    from llama_cpp import Llama, __version__
    parser = argparse.ArgumentParser()
    parser.add_argument("weights", type=Path)
    args = parser.parse_args()
    with args.weights.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != WEIGHTS or __version__ != "0.3.38":
            raise ValueError("wrong weights or runtime")
    model = Llama(model_path=str(args.weights), **SETTINGS)
    for task, arm in order():
        print(encode(trial(model, task, arm)), flush=True)
