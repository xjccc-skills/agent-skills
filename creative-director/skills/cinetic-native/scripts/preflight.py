"""Offline, read-only source/runtime diagnostic; never install or render."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import subprocess

BASE = Path(__file__).resolve().parents[1]
PLUGIN = BASE.parents[1]
PIN = BASE / "references/upstream-pin.json"
MODULES = ("numpy", "scipy.spatial", "cv2", "skia", "uharfbuzz")


def blob_id(content):
    return hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()


def verify_sources(root, entries, *, allow_node_modules=False):
    errors = []
    if not root.is_dir() or root.is_symlink():
        return ["source_directory_missing"]
    expected = {entry["path"] for entry in entries}
    for directory, dirs, filenames in os.walk(root, followlinks=False):
        parent = Path(directory)
        for name in list(dirs):
            item = parent / name
            relative = item.relative_to(root).as_posix()
            if item.is_symlink():
                errors.append(relative)
                dirs.remove(name)
            elif allow_node_modules and relative == "kit/node_modules":
                dirs.remove(name)
        for name in filenames:
            relative = (parent / name).relative_to(root).as_posix()
            if relative not in expected:
                errors.append(relative)
    for entry in entries:
        pieces = Path(entry["path"]).parts
        if not pieces or Path(entry["path"]).is_absolute() or ".." in pieces:
            raise ValueError("invalid pinned path")
        candidate = root
        for piece in pieces:
            candidate = candidate / piece
            if candidate.is_symlink():
                errors.append(entry["path"])
                break
        else:
            try:
                if not candidate.is_file() or candidate.stat().st_size != entry["size"]:
                    errors.append(entry["path"])
                elif blob_id(candidate.read_bytes()) != entry["blob"]:
                    errors.append(entry["path"])
            except OSError:
                errors.append(entry["path"])
    return sorted(set(errors))


def command_version(command, minimum=None):
    try:
        output = subprocess.run(command, check=True, capture_output=True, text=True,
                                timeout=10, stdin=subprocess.DEVNULL).stdout
        match = re.search(r"(?:^|\s)v?(\d+)\.\d+", output)
        return bool(match and (minimum is None or int(match.group(1)) >= minimum))
    except (OSError, subprocess.SubprocessError):
        return False


def studio_dependencies(importer=importlib.import_module):
    result = {}
    for name in MODULES:
        try:
            importer(name)
            result[name] = True
        except Exception:
            result[name] = False
    return result


def remotion_dependencies(root):
    kit = root / "kit"
    try:
        package = json.loads((kit / "package.json").read_text())
        lock = json.loads((kit / "package-lock.json").read_text())["packages"]
        dependencies = package.get("dependencies", {}) | package.get("devDependencies", {})
        result = {}
        for name in dependencies:
            installed = kit / "node_modules" / name / "package.json"
            expected = lock.get("node_modules/" + name, {}).get("version")
            try:
                result[name] = bool(expected and json.loads(installed.read_text()).get("version") == expected)
            except (OSError, ValueError, TypeError):
                result[name] = False
        return result
    except (OSError, ValueError, TypeError, KeyError):
        return {"dependency_inventory": False}


def assess(engine, source=None, importer=importlib.import_module):
    pin = json.loads(PIN.read_text())
    root = PLUGIN / "vendor/cinetic-studio" if engine == "studio" else source
    errors = verify_sources(root, pin[engine], allow_node_modules=engine == "remotion") if root else ["source_directory_missing"]
    tools = {"ffmpeg": command_version(["ffmpeg", "-version"], 6),
             "ffprobe": command_version(["ffprobe", "-version"], 6)}
    dependencies = studio_dependencies(importer) if engine == "studio" else {}
    if engine == "remotion":
        tools["node"] = command_version(["node", "--version"], 22)
        # Never parse an unverified local kit or import its code.
        dependencies = remotion_dependencies(root) if not errors else {"source_unverified": False}
    return {"engine": engine, "commit": pin["commit"], "sourceVerified": not errors,
            "sourceErrors": errors, "dependencies": dependencies, "tools": tools,
            "preflightPassed": not errors and all(dependencies.values()) and all(tools.values()),
            "nativeRenderVerified": False, "productionReady": False,
            "nextChecks": (["actual_isolated_native_helper_smoke", "licensed_fonts_audio", "decoded_cut_review"]
                           if engine == "studio" else ["full_lockfile_and_Chromium_verification", "isolated_offline_render", "decoded_cut_review"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("studio", "remotion"))
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    if args.engine == "studio" and args.source is not None:
        parser.error("Studio always uses the vendored source")
    report = assess(args.engine, args.source)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["preflightPassed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
