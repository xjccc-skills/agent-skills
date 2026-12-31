"""Local Ollama only. Record every response, including malformed or truncated proposals."""
import hashlib
import re

from project16 import ROOT
from output_contract import decode
import run as host

MODELS = {"small": "qwen2.5-coder:1.5b", "large": "qwen2.5-coder:7b", "other": "deepseek-coder:6.7b"}
PINS = {"small": "d7372fd828518a4d38b1eb196c673c31a85f2ed302b3d1e406c4c2d1b64a0668",
        "large": host.DIGEST}
VERSION = "0.12.11"


def check_model(tier, digest):
    if not re.fullmatch("[a-f0-9]{64}", digest) or digest != PINS.get(tier, digest):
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
