"""Image-only additions to the model clients. Keep D2's fingerprinted sources intact."""
import base64
import json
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


def catalog(host: str) -> tuple[str, dict[str, str | None]]:
    """Only include models with explicit image input support. Never send probe images."""
    models = {}
    if host == "ollama":
        version = hosts._ollama("version").get("version")
        models = {name: digest for name, digest in hosts._weights().items() if _vision_weight(name)}
    elif host == "codex":
        version = hosts._cli(["codex", "--version"]).strip()
        for item in hosts._models(json.loads(hosts._cli(["codex", "debug", "models"]))):
            modes = item.get("input_modalities")
            if (item.get("visibility") == "list" and item.get("supported_in_api") is True
                    and isinstance(modes, list) and "text" in modes and "image" in modes):
                name = hosts.validate_model(item.get("slug"))
                if name in models:
                    raise ValueError("duplicate Codex model")
                models[name] = None
    else:
        raise ValueError("unknown vision host")
    if not isinstance(version, str) or not version.strip() or not version.isprintable():
        raise ValueError("invalid client version")
    return version, models


def _codex(model, prompt, images, timeout):
    # Never pass original filenames, report paths or the directory containing other submissions.
    with tempfile.TemporaryDirectory(prefix="vision-") as directory:
        args = ["codex", "exec"]
        for name, data in zip(("narrow.png", "wide.png"), images, strict=True):
            path = Path(directory) / name
            path.write_bytes(data)
            args.extend(["--image", str(path)])
        args.extend([
            "--json", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
            "--sandbox", "read-only", "--model", model,
            "-c", "project_doc_max_bytes=0", "-c", 'approval_policy="never"', "-c", 'web_search="disabled"',
            "-c", "features={shell_tool=false, unified_exec=false, apps=false, plugins=false, memories=false, "
            "hooks=false, multi_agent=false, multi_agent_v2=false, skill_search=false, "
            "skill_mcp_dependency_install=false, tool_suggest=false, sleep_tool=false, goals=false, "
            "unbounded_connection_retries=false, browser_use=false, computer_use=false, image_generation=false, "
            "view_image=false, code_mode_host=false, skip_host_skill_discovery=true}", "-",
        ])
        return hosts._codex(hosts._cli(args, prompt, timeout))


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
            images: tuple[bytes, bytes], timeout: int) -> tuple[str, dict, str]:
    """Send one anonymous narrow/wide pair to a selected judge in a fresh turn."""
    hosts.validate_model(model)
    if type(timeout) is not int or timeout < 1:
        raise ValueError("invalid model timeout")
    if (not isinstance(images, tuple) or len(images) != 2
            or any(not isinstance(png, bytes) or not png.startswith(b"\x89PNG\r\n\x1a\n") for png in images)):
        raise ValueError("expected two PNG screenshots")
    if host == "codex" and expected is None:
        return _codex(model, prompt, images, timeout)
    if host == "ollama":
        return _ollama(model, expected, prompt, images, timeout)
    raise ValueError("invalid vision host or model digest")
