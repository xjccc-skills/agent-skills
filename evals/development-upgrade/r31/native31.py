"""One ChatGPT-authenticated GPT, isolated contexts, bounded waiting, no model fallback."""
import re
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic_ns

import bootstrap31
import adapter30
import native24
import transport31

MODEL = re.compile(r"gpt-[A-Za-z0-9][A-Za-z0-9._-]{0,140}")
VERSION = re.compile(r"codex-cli [0-9]+(?:\.[0-9]+)+(?:[-+][a-zA-Z0-9.+-]{1,60})?")
FAILURES = ("", "timeout", "cli_unavailable", "read_only_filesystem", "cli_arguments", "unsupported_or_denied")
TIMEOUT = 180


def select(requested=None):
    if requested is not None and not MODEL.fullmatch(requested):
        raise ValueError("请使用不带前缀的官方 GPT 型号")
    names = [requested, "codex/" + requested] if requested else None
    version, catalog = adapter30.catalog("codex", names)
    if not VERSION.fullmatch(version):
        raise ValueError("无法核实 CLI 版本")
    models = {}
    for slug, entry in catalog.items():
        name = slug.removeprefix("codex/")
        if not MODEL.fullmatch(name):
            continue
        if name in models and models[name] != entry:
            raise ValueError("目录中存在能力冲突的同名型号")
        models[name] = entry
    available = [name for name, entry in models.items() if "low" in entry["efforts"]]
    if not available or requested is not None and requested not in available:
        raise ValueError("找不到支持 low 的指定官方 GPT，请核对 ChatGPT 登录和裸型号")
    return version, requested or available[0]


def verified(version):
    try:
        return adapter30._version() == version
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def command(model):
    if not MODEL.fullmatch(model):
        raise ValueError("非官方 GPT 型号")
    args = native24._command({"effort": "low"}, model, None)
    for setting in (adapter30.PROVIDER, 'forced_login_method="chatgpt"',
                    "model_providers.openai.supports_websockets=false",
                    "features.unbounded_connection_retries=false"):
        args[-1:-1] = ["-c", setting]
    return args


def failure(result):
    if result.returncode:
        if "read-only file system" in result.stderr.lower():
            return "read_only_filesystem"
        if "unexpected argument" in result.stderr.lower():
            return "cli_arguments"
        if adapter30._denied(result.stdout):
            return "unsupported_or_denied"
    return ""


def request(model, version, prompt):
    start = monotonic_ns()
    with TemporaryDirectory(prefix="turn-") as root:
        try:
            result = subprocess.run(command(model), input=prompt, cwd=root, capture_output=True,
                                    encoding="utf-8", env=adapter30._environment(), timeout=TIMEOUT)
            text, code, issue = result.stdout, result.returncode, failure(result)
        except subprocess.TimeoutExpired as exc:
            text = (exc.stdout or b"").decode("utf-8", errors="replace")
            code, issue = -1, "timeout"
        except (OSError, UnicodeError):
            text, code, issue = "", -1, "cli_unavailable"
    elapsed = monotonic_ns() - start
    return dict(ns=elapsed, failure=issue, saved=transport31.capture(text, code, version))
