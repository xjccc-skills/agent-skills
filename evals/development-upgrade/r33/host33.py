"""Select a bare GPT using only the authenticated ChatGPT catalog, without a test turn."""
import bootstrap33
from adapter30 import PROVIDER
import native31
import native32
from paper import decode

request = native32.request
verified = native32.verified


def select(pinned=None):
    if pinned is not None:
        return native32.select(pinned)
    version = native32._version()
    raw = native32._metadata("debug", "models", "-c", PROVIDER,
                             "-c", f'openai_base_url="{native32._BACKEND}"', "-c", native32._LOGIN)
    catalog = decode(raw.stdout)
    if not isinstance(catalog, dict) or not isinstance(catalog.get("models"), list):
        raise ValueError("官方型号目录无效")
    models = {}
    for entry in catalog["models"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("slug"), str):
            continue
        slug = entry["slug"]
        model = slug.removeprefix("codex/")
        if (entry.get("visibility") != "list" or entry.get("supported_in_api") is not True
                or not native31.MODEL.fullmatch(model)):
            continue
        if slug in models:
            raise ValueError("官方目录存在重复型号")
        models[slug] = entry
    for slug, entry in models.items():
        levels = entry.get("supported_reasoning_levels")
        if not isinstance(levels, list) or not any(isinstance(x, dict) and x.get("effort") == "low" for x in levels):
            continue
        model = slug.removeprefix("codex/")
        caps = native32._capabilities(entry)
        for alias in (model, "codex/" + model):
            if alias in models and native32._capabilities(models[alias]) != caps:
                raise ValueError("官方目录同名型号能力冲突")
        return version, model
    raise ValueError("未发现支持 low 的官方 GPT，请检查 ChatGPT 登录和客户端目录")
