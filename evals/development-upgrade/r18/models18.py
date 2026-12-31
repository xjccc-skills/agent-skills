"""Local Ollama only. Record every response, including malformed or truncated proposals."""
import hashlib
import re

from print_project import ROOT
from output_contract import decode
import run as host

MODELS = {"strong": "qwen2.5-coder:14b", "large": "qwen2.5-coder:7b", "other": "deepseek-coder:6.7b"}
PINS = {"other": "ce298d984115b93bb1b191b47fee6b39e4e9fbd5f18e651c02f9fa74e0edcd13",
        "strong": "9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849",
        "large": host.DIGEST}
VERSION = "0.12.11"


def check_model(tier, digest):
    if not re.fullmatch("[a-f0-9]{64}", digest) or digest != PINS[tier]:
        raise ValueError("model digest mismatch")


def request(tier, text, fields, calls, replay):
    model = MODELS[tier]
    spec = {field: {"type": "string"} for field in fields}
    schema = dict(type="object", properties=spec, required=list(spec), additionalProperties=False)
    body = dict(model=model, messages=[dict(role="user", content=text)], options=host.OPTIONS,
                format=schema, stream=False, keep_alive="20m")
    key = hashlib.sha256(host.encode(body).encode()).hexdigest()
    if replay is None:
        raw = host.api("chat", body)
    else:
        entry = next(replay)
        if key != entry["request"]:
            raise RuntimeError("request differs")
        raw = entry["response"]
    if (raw["model"] != model or raw["done"] is not True
            or not 0 < raw["prompt_eval_count"] < host.OPTIONS["num_ctx"] - host.OPTIONS["num_predict"]
            or raw["eval_count"] <= 0):
        raise RuntimeError("incomplete native counters")
    calls.append(dict(request=key, response=raw))
    if raw.get("done_reason") != "stop":
        raise ValueError("incomplete response")
    return decode(raw["message"]["content"], spec)
