"""Continue one pinned GPT over the CLI's ChatGPT HTTPS transport. See CONNECTION.md."""
import os
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic_ns

import bootstrap32
import adapter30
import native24
import native31
from paper import decode, encode, validate_names
import transport31

TIMEOUT = native31.TIMEOUT
STRATEGY = "chatgpt_https"
_BACKEND = "https://chatgpt.com/backend-api/codex"
_LOGIN = 'forced_login_method="chatgpt"'
_AUTH_OVERRIDES = {
    "CODEX_API_KEY", "CODEX_ACCESS_TOKEN", "CODEX_REFRESH_TOKEN_URL_OVERRIDE",
    "CODEX_REVOKE_TOKEN_URL_OVERRIDE", "CODEX_APP_SERVER_LOGIN_CLIENT_ID",
}


def _environment():
    # Retain the CLI's own login location. Never supply key, token or workload credentials.
    return {key: os.environ[key] for key in os.environ
            if not key.startswith("OPENAI_") and key not in _AUTH_OVERRIDES}


def _metadata(*args):
    with TemporaryDirectory(prefix="catalog-") as root:
        result = subprocess.run(["codex", *args], stdin=subprocess.DEVNULL, cwd=root,
                                env=_environment(), capture_output=True, encoding="utf-8", timeout=30)
    if result.returncode:
        raise ValueError("无法核验 Codex CLI、ChatGPT 登录或官方目录")
    return result


def _version():
    login = _metadata("login", "status", "-c", adapter30.PROVIDER)
    if "Logged in using ChatGPT" not in login.stdout.splitlines() + login.stderr.splitlines():
        raise ValueError("需要使用 ChatGPT 登录 Codex")
    version = _metadata("--version").stdout.strip()
    if not native31.VERSION.fullmatch(version):
        raise ValueError("无法核实 CLI 版本")
    return version


def verified(version: str) -> bool:
    try:
        return _version() == version
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def _check_model(model):
    if not isinstance(model, str) or not native31.MODEL.fullmatch(model):
        raise ValueError("需要原始批次中的裸 GPT 型号")


def _capabilities(item):
    levels = item.get("supported_reasoning_levels")
    if not isinstance(levels, list) or not all(isinstance(entry, dict) for entry in levels):
        raise ValueError("原始型号的能力记录无效")
    efforts = validate_names([entry.get("effort") for entry in levels])
    default = item.get("default_reasoning_level")
    if "low" not in efforts or default is not None and not isinstance(default, str):
        raise ValueError("原始型号不支持 low 或能力记录无效")
    return sorted(efforts), default


def select(model: str) -> tuple[str, str]:
    """Only inspect the original model and its codex/ spelling in the official catalog."""
    _check_model(model)
    version = _version()
    raw = _metadata("debug", "models", "-c", adapter30.PROVIDER,
                    "-c", f'openai_base_url="{_BACKEND}"', "-c", _LOGIN)
    catalog = decode(raw.stdout)
    if not isinstance(catalog, dict) or not isinstance(catalog.get("models"), list):
        raise ValueError("官方目录无效")
    matches = {}
    for item in catalog["models"]:
        if (not isinstance(item, dict) or item.get("slug") not in (model, "codex/" + model)
                or item.get("visibility") != "list" or item.get("supported_in_api") is not True):
            continue
        slug = item["slug"]
        if slug in matches:
            raise ValueError("原始型号的目录记录重复")
        matches[slug] = _capabilities(item)
    if not matches or (len(matches) == 2 and matches[model] != matches["codex/" + model]):
        raise ValueError("未找到原始型号或同名能力冲突，不能换型")
    return version, model


def command(model: str, version: str) -> list[str]:
    _check_model(model)
    if not isinstance(version, str) or not native31.VERSION.fullmatch(version):
        raise ValueError("无法核实 CLI 版本")
    # The reserved openai ID ignores supports_websockets=false. A distinct ID keeps
    # these controls, while OpenAI name, route, version header and login remain first-party.
    provider = {
        "name": "OpenAI", "base_url": _BACKEND, "wire_api": "responses",
        "requires_openai_auth": True, "supports_websockets": False,
        "http_headers.version": version.removeprefix("codex-cli "),
        "request_max_retries": 0, "stream_max_retries": 0,
    }
    settings = ['model_provider="r32_chatgpt"', _LOGIN, "features.unbounded_connection_retries=false"]
    settings.extend(f"model_providers.r32_chatgpt.{key}={encode(value)}" for key, value in provider.items())
    args = native24._command({"effort": "low"}, model, None)
    args.insert(-1, "--strict-config")
    for setting in settings:
        args[-1:-1] = ["-c", setting]
    return args


def request(model: str, version: str, prompt: str) -> dict:
    args = command(model, version)
    start = monotonic_ns()
    with TemporaryDirectory(prefix="turn-") as root:
        try:
            result = subprocess.run(args, input=prompt, cwd=root, capture_output=True,
                                    encoding="utf-8", env=_environment(), timeout=TIMEOUT)
            text, code, issue = result.stdout, result.returncode, native31.failure(result)
        except subprocess.TimeoutExpired as exc:
            text = (exc.stdout or b"").decode("utf-8", errors="replace")
            code, issue = -1, "timeout"
        except (OSError, UnicodeError):
            text, code, issue = "", -1, "cli_unavailable"
    elapsed = monotonic_ns() - start
    return dict(ns=elapsed, failure=issue, saved=transport31.capture(text, code, version))
