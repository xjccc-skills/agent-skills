"""Image-only additions to the model clients for blind visual scoring."""
import base64
from pathlib import Path
import tempfile

import model_hosts as hosts


def _vision_weight(name, timeout=30):
    info = hosts._ollama("show", {"model": name}, timeout)
    capabilities = info.get("capabilities")
    metadata = info.get("model_info")
    return (hosts._local(info) and isinstance(capabilities, list)
            and "completion" in capabilities and "vision" in capabilities
            and isinstance(metadata, dict) and isinstance(metadata.get("general.architecture"), str)
            and bool(metadata["general.architecture"].strip()))


def catalog(host: str, *, levels=None) -> tuple[str, dict[str, str | None]]:
    """Only include models with explicit image input support. Never send probe images."""
    if host == "codex":
        return hosts._codex_catalog(vision=True, levels=levels)
    if host == "ollama":
        version = hosts._ollama("version").get("version")
        models = {name: digest for name, digest in hosts._weights().items() if _vision_weight(name)}
    else:
        raise ValueError("unknown vision host")
    if not isinstance(version, str) or not version.strip() or not version.isprintable():
        raise ValueError("invalid client version")
    return version, models


def _codex(model, prompt, images, timeout, effort):
    # Never pass original filenames, report paths or the directory containing other submissions.
    with tempfile.TemporaryDirectory(prefix="vision-") as directory:
        paths = [Path(directory) / name for name in ("narrow.png", "wide.png")]
        for path, data in zip(paths, images, strict=True):
            path.write_bytes(data)
        return hosts._codex_request(model, prompt, timeout, effort, images=paths)


def _ollama(model, expected, prompt, images, timeout):
    if (not expected or hosts._weights(timeout).get(model) != expected
            or not _vision_weight(model, timeout)):
        raise hosts._HostChanged("local vision model changed")
    encoded = [base64.b64encode(image).decode("ascii") for image in images]
    body = dict(model=model, messages=[dict(role="user", content=prompt, images=encoded)],
                format="json", stream=False, keep_alive=0,
                options=dict(temperature=0, num_ctx=32768, num_predict=4096))
    result = hosts._ollama("chat", body, timeout)
    hosts._reject_tools(result)
    message = hosts._object(result.get("message"))
    hosts._reject_tools(message)
    if result.get("model") != model or not hosts._local(result) or message.get("role") != "assistant":
        raise ValueError("unexpected Ollama response")
    reason = result.get("done_reason")
    if result.get("done") is not True or reason not in ("stop", "length"):
        raise hosts._Incomplete("incomplete Ollama response")
    usage = dict(input_tokens=result.get("prompt_eval_count"), output_tokens=result.get("eval_count"))
    return hosts._answer(message.get("content"), usage, "ok" if reason == "stop" else "truncated")


def request(host: str, model: str, expected: str | None, prompt: str,
            images: tuple[bytes, bytes], timeout: int, effort: str | None = None) -> tuple[str, dict, str]:
    """Send one anonymous narrow/wide pair to a selected judge in a fresh turn."""
    hosts.validate_model(model)
    if type(timeout) is not int or timeout < 1:
        raise ValueError("invalid model timeout")
    if (not isinstance(images, tuple) or len(images) != 2
            or any(not isinstance(png, bytes) or not png.startswith(b"\x89PNG\r\n\x1a\n") for png in images)):
        raise ValueError("expected two PNG screenshots")
    if host == "codex" and expected is None:
        return _codex(model, prompt, images, timeout, effort)
    if host == "ollama" and effort is None:
        return _ollama(model, expected, prompt, images, timeout)
    raise ValueError("invalid vision host or model digest")
