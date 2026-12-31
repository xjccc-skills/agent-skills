"""Validate the first-party skill distribution without installing or running skills."""
import json
from pathlib import Path, PureWindowsPath
import sys
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt
import yaml


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_SKILLS = {
    "clean-code": ("clean-code",),
    "development-delivery": ("development-delivery", "deliver"),
    "development-team": (
        "development-team", "feature-architect", "frontend-builder", "client-builder",
        "backend-builder", "ui-reviewer", "code-reviewer", "qa-verifier",
    ),
    "design-system": ("design-system",),
    "creative-director": ("cinetic-native",),
}

MARKDOWN = MarkdownIt("commonmark")
# We inspect destinations, not render them. Include file: links so they can be
# rejected as nonportable local dependencies rather than ignored by the parser.
MARKDOWN.validateLink = lambda _target: True


class ValidationError(ValueError):
    """Distribution content does not match the documented contract."""


class UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise yaml.YAMLError("duplicate mapping key")
        return mapping


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def load_mapping(path, parser):
    try:
        value = parser(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError) as error:
        raise ValidationError(f"{path}: {error}") from error
    require(isinstance(value, dict), f"{path}: expected a mapping")
    return value


def load_yaml(text):
    return yaml.load(text, Loader=UniqueKeyLoader)


def split_skill(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    require(lines and lines[0] == "---", f"{path}: frontmatter missing")
    try:
        end = lines.index("---", 1)
        metadata = load_yaml("\n".join(lines[1:end]))
    except (ValueError, yaml.YAMLError) as error:
        raise ValidationError(f"{path}: invalid YAML frontmatter: {error}") from error
    require(isinstance(metadata, dict), f"{path}: expected frontmatter mapping")
    return metadata, "\n".join(lines[end + 1:])


def within_plugin(path, plugin):
    resolved = path.resolve()
    require(resolved.is_relative_to(plugin), f"{path}: outside plugin directory")
    return resolved


def markdown_content(tokens):
    """A title, thematic rule or hidden HTML comment alone is not an instruction."""
    heading = False
    for token in tokens:
        if token.type == "heading_open":
            heading = True
        elif token.type == "heading_close":
            heading = False
        elif token.type in ("fence", "code_block") and token.content.strip():
            return True
        elif token.type == "inline" and not heading:
            if any(child.type in ("text", "code_inline") and child.content.strip()
                   for child in token.children or ()):
                return True
    return False


def link_destinations(tokens):
    for token in tokens:
        if token.type in ("link_open", "image"):
            target = token.attrGet("href" if token.type == "link_open" else "src")
            if target is not None:
                yield target
        yield from link_destinations(token.children or ())


def validate_link(doc, plugin, target):
    try:
        url = urlsplit(target)
    except ValueError as error:
        raise ValidationError(f"{doc}: invalid link {target!r}") from error
    if url.scheme in ("http", "https", "mailto"):
        return  # Remote references are never fetched by this check.
    path_text = unquote(url.path)
    require(not url.scheme and not url.netloc,
            f"{doc}: unsupported or nonportable link {target!r}")
    if not path_text:
        return  # In-document anchors and query strings need no packaged file.
    require(not Path(path_text).is_absolute() and not PureWindowsPath(path_text).anchor
            and "\\" not in path_text and "\x00" not in path_text,
            f"{doc}: nonportable absolute link {target!r}")
    path = (doc.parent / path_text).resolve()
    require(path.is_relative_to(plugin), f"{doc}: link {target!r} escapes plugin directory")
    require(path.exists(), f"{doc}: missing local reference {target!r}")


def validate_markdown(doc, plugin, body=None, require_body=False):
    within_plugin(doc, plugin)
    if body is None:
        body = doc.read_text(encoding="utf-8")
    tokens = MARKDOWN.parse(body)
    if require_body:
        require(markdown_content(tokens), f"{doc}: empty instruction body")
    for target in link_destinations(tokens):
        validate_link(doc, plugin, target)


def validate_skill(skill, plugin):
    within_plugin(skill, plugin)
    metadata, body = split_skill(skill)
    require(metadata.get("name") == skill.parent.name, f"{skill}: name must match its directory")
    description = metadata.get("description")
    require(isinstance(description, str) and description.strip(),
            f"{skill}: description must be a nonempty string")
    validate_markdown(skill, plugin, body, require_body=True)

    if skill.parent.name == "deliver" and plugin.name == "development-delivery":
        require(metadata.get("disable-model-invocation") is True,
                f"{skill}: Claude must disable automatic invocation")
        path = skill.parent / "agents/openai.yaml"
        within_plugin(path, plugin)
        host = load_mapping(path, load_yaml)
        policy = host.get("policy")
        require(isinstance(policy, dict) and policy.get("allow_implicit_invocation") is False,
                f"{path}: Codex must disable automatic invocation")


def catalog_entries(path):
    manifest = load_mapping(path, json.loads)
    plugins = manifest.get("plugins")
    require(isinstance(plugins, list), f"{path}: plugins must be a list")
    result = {}
    for entry in plugins:
        require(isinstance(entry, dict) and isinstance(entry.get("name"), str),
                f"{path}: plugin name missing")
        require(entry["name"] not in result, f"{path}: duplicate plugin {entry['name']}")
        result[entry["name"]] = entry
    return result


def validate_plugin(root, name, entries, claude, codex):
    plugin = within_plugin(root / name, root)
    for host in ("claude", "codex"):
        path = plugin / f".{host}-plugin/plugin.json"
        within_plugin(path, plugin)
        manifest = load_mapping(path, json.loads)
        require(manifest.get("name") == name, f"{path}: plugin name mismatch")
        version = manifest.get("version")
        require(isinstance(version, str) and version and version == claude.get("version"),
                f"{path}: plugin version mismatch")
        require(manifest.get("skills") == "./skills/", f"{path}: invalid skills entry point")

    require(claude.get("source") == f"./{name}", f"{name}: invalid Claude source")
    require(codex.get("source") == {"source": "local", "path": f"./{name}"},
            f"{name}: invalid Codex source")
    skills_dir = within_plugin(plugin / "skills", plugin)
    for entry in entries:
        skill = skills_dir / entry / "SKILL.md"
        require(skill.is_file(), f"{skill}: required skill missing")
        if name in {"creative-director", "design-system"}:
            metadata = skill.parent / "agents/openai.yaml"
            require(within_plugin(metadata, plugin).is_file(), f"{metadata}: missing")

    for skill in sorted(skills_dir.glob("*/SKILL.md")):
        validate_skill(skill, plugin)
        print("ok", skill.relative_to(root))

    # Follow packaged first-party guides without recursively traversing pinned
    # third-party source. Cinetic retains its independent distribution checks.
    for guide in sorted(skills_dir.glob("*/references/**/*.md")):
        validate_markdown(guide, plugin, require_body=True)
    print("name/version agreement:", name, claude["version"])


def validate_repository(root):
    root = root.resolve()
    claude = catalog_entries(root / ".claude-plugin/marketplace.json")
    codex = catalog_entries(root / ".agents/plugins/marketplace.json")
    require(set(claude) == set(codex) == set(REQUIRED_SKILLS), "catalog plugins disagree")
    for name, entries in REQUIRED_SKILLS.items():
        validate_plugin(root, name, entries, claude[name], codex[name])


def main():
    try:
        validate_repository(ROOT)
    except (OSError, ValueError) as error:
        print(f"Skill validation failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
