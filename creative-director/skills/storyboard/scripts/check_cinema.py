"""Inspect a cinema v2 plan locally. The application's parser owns admission."""
import argparse
import json
import re
from collections import Counter
from itertools import groupby
from math import ceil
from pathlib import Path


def require(ok, why):
    if not ok:
        raise ValueError(why)


def integer(value, low, high, name):
    require(type(value) is int and low <= value <= high, name)
    return value


def selection_count(cinema, size):
    if "precision" in cinema:
        require(cinema["precision"] is True, "precision must be true or omitted")
    if "count" in cinema:
        require(cinema.get("precision") and cinema["coverage"] == "highlights",
                "count requires precision highlights")
        return integer(cinema["count"], 1, size, "selection count")


def check_craft(craft, number):
    require(isinstance(craft, dict), "craft must be an object")
    focus = craft["focus"]
    require(isinstance(focus, list) and len(focus) == 2 and
            all(type(n) in (int, float) and 0 <= n <= 1 for n in focus), "normalized focus")
    require(craft["motif"] in ("ring", "wave", "line", "arch", "leaf", "none"), "unknown motif")
    require(craft["move"] in ("push", "pull", "left", "right", "hold"), "unknown move")
    require(isinstance(craft["color"], str) and re.fullmatch(r"#[0-9a-fA-F]{6}", craft["color"]),
            "expected #RRGGBB color")
    if "link" in craft:
        return integer(craft["link"], 1, number - 1, "link must reference an earlier shot")


def foley_frames(shot, precision):
    start, end = shot["startFrame"], shot["endFrame"]
    if shot["sfx"] == "sweep":
        return [start]
    if precision and shot["effect"] == "sequence" and shot["sfx"] == "shutter":
        size = len(shot["layers"])
        return [start + ceil((end - start - 1) * i / size) for i in range(1, size)]
    return [(start + end) / 2]


def check_layers(layers, landscape, unused):
    require(isinstance(layers, list) and 1 <= len(layers) <= 3, "expected 1–3 primary layers")
    cursor = 0
    for layer in layers:
        asset = layer["assetId"]
        require(asset in unused, "repeated or unknown primary ID")
        unused.remove(asset)
        require(layer.get("fit", "cover") in ("cover", "contain") and "extension" not in layer,
                "invalid photo fit")
        for camera in (layer["from"], layer["to"]):
            for key, low, high in (("cx", 0, 1), ("cy", 0, 1), ("zoom", 1, 2)):
                value = camera[key]
                require(type(value) in (int, float) and low <= value <= high, f"invalid camera {key}")
        box = layer["boxPx"]
        require(isinstance(box, list) and len(box) == 4 and all(type(n) is int for n in box),
                "expected four integer coordinates")
        x, y, w, h = box
        if not landscape:
            x, y, w, h = y, x, h, w
        require(0 <= x - cursor <= (32 if cursor else 0) and w >= 180 and y == 0 and h == 1080,
                "check layer orientation, size, overlap or gutter")
        cursor = x + w
    require(cursor == 1920, "incomplete canvas")


def check_transition(shot, previous_end):
    at = shot["startFrame"]
    if not at:
        require("transitionIn" not in shot, "opening has no incoming transition")
        return 0
    cut = shot["transitionIn"]
    kind = cut["kind"]
    require(kind in ("cut", "dissolve", "warm-flash", "iris", "wipe-down"), "unknown transition")
    first = integer(cut["startFrame"], previous_end, at, "transition overlap")
    last = integer(cut["endFrame"], at, shot["endFrame"], "transition end")
    radius = at - first
    require(last - at == radius and (radius == 0 if kind == "cut" else 1 <= radius <= 30),
            "transition must straddle the cut symmetrically")
    return last


def caption_hold(shot):
    caption = shot["caption"]
    first = integer(caption["startFrame"], shot["startFrame"], shot["endFrame"] - 1, "caption start")
    last = integer(caption["endFrame"], first + 1, shot["endFrame"], "caption end")
    lines = caption["lines"]
    require(isinstance(lines, list) and 1 <= len(lines) <= 3 and
            all(isinstance(line, str) and line.strip() for line in lines), "caption text")
    hold_ms = (last - first) * 1000 / 60
    for name in ("fadeInMs", "fadeOutMs"):
        hold_ms -= integer(caption[name], 0, 12000, name)
    require(hold_ms >= 0, "caption fades exceed the interval")
    return round(hold_ms)


def caption_window(shot, next_cut):
    # Work in 1/60 ms ticks so a caption exactly at the minimum stays clear.
    caption = shot["caption"]
    start, end = shot["startFrame"], shot["endFrame"]
    first = max(caption["startFrame"] * 1000 + caption["fadeInMs"] * 60,
                shot.get("transitionIn", {}).get("endFrame", start) * 1000)
    last = min(caption["endFrame"] * 1000 - caption["fadeOutMs"] * 60,
               next_cut.get("startFrame", end) * 1000)
    if shot["effect"] == "title":
        first = max(first, start * 1000 + (end - start) * 370)
        last = min(last, start * 1000 + (end - start) * 750)
    characters = sum(map(len, caption["lines"]))
    return max(0, last - first) / 60, min(3000, max(800, characters * 160))


def playback_prompts(shots, asset_count):
    prompts = []

    def suggest(code, first, last, action, **details):
        prompts.append({
            "code": code, "severity": "warning", "firstShot": first["shot"], "lastShot": last["shot"],
            "startMs": round(first["startFrame"] * 1000 / 60),
            "endMs": round(last["endFrame"] * 1000 / 60),
            "effect": first["effect"], "action": action, **details,
        })

    for effect, run in groupby(shots, key=lambda shot: shot["effect"]):
        group = list(run)
        if effect in ("panels", "orbit") and len(group) >= 4:
            suggest("layout_run", group[0], group[-1], "Try a single still to break the repetition.")
    for index, shot in enumerate(shots):
        if shot["effect"] == "wall" and asset_count >= 20:
            overview = (shot["endFrame"] - shot["startFrame"]) * 130 / 60
            if overview < 750:
                suggest("wall_hold", shot, shot, "Pause longer at the full photo wall.",
                        clearMs=round(overview), targetMs=750)
        if "caption" in shot:
            transition = shots[index + 1]["transitionIn"] if index + 1 < len(shots) else {}
            clear, target = caption_window(shot, transition)
            if clear < target:
                suggest("caption_hold", shot, shot, "Try fewer words or a longer unobstructed hold.",
                        clearMs=round(clear), targetMs=target)
    return sorted(prompts, key=lambda item: item["startMs"])


def check(plan, select=None):
    c, t, shots = plan["cinema"], plan["timeline"], plan["shots"]
    require(plan["profile"] == "director-v1" and c["version"] == 2, "expected cinema v2")
    require(plan["source"] in ("deepseek", "mixed", "fallback"), "source")
    require(type(plan["review"]) is bool, "review")
    require(c["coverage"] in ("all", "highlights"), "unsupported coverage")
    dimensions = t["width"], t["height"]
    landscape = dimensions == (1920, 1080)
    require(t["fps"] == 60 and (landscape or dimensions == (1080, 1920)), "canvas or frame rate")
    require(c["aspect"] in ("auto", "landscape" if landscape else "portrait"), "aspect mismatch")
    total = integer(t["totalFrames"], 48, 108000, "frame count")
    ms = plan["requestedDurationMs"]
    if ms is not None:
        require((integer(ms, 800, 1800000, "duration") * 60 + 500) // 1000 == total, "duration mismatch")

    assets = plan["assets"]
    require(isinstance(assets, list) and 1 <= len(assets) <= 512, "asset count")
    precision = c.get("precision", False)
    count = selection_count(c, len(assets))
    if select is not None:
        integer(select, 1, len(assets), "requested photo count")
    ids = [a["id"] for a in assets]
    require(ids == [f"P{i+1:02d}" for i in range(len(ids))], "expected canonical asset IDs in source order")
    require(isinstance(shots, list) and 1 <= len(shots) <= len(ids), "shot count")
    sound = plan["sound"]
    require(type(sound["ambience"]) is bool and type(sound["loop"]) is bool, "audio switches")
    require(sound["music"] in ("smart", "custom", "none"), "unsupported music")

    unused = set(ids)
    starts, events, holds, callbacks = [], [], [], []
    cursor = previous_end = 0
    for number, shot in enumerate(shots, 1):
        try:
            integer(shot["shot"], number, number, "unexpected shot number")
            integer(shot["startFrame"], cursor, cursor, "gap or overlap")
            end = integer(shot["endFrame"], cursor + 48, cursor + 720, "duration outside 48–720 frames")
            check_layers(shot["layers"], landscape, unused)
            effect, sfx = shot["effect"], shot["sfx"]
            require(effect in ("photo", "title", "panels", "sequence", "match", "orbit", "window", "wall"),
                    "unsupported effect")
            if effect in ("panels", "sequence"):
                require(len(shot["layers"]) >= 2, f"{effect} needs two or three primary layers")
            elif effect != "orbit":
                require(len(shot["layers"]) == 1, f"{effect} needs one primary layer")
            if effect == "wall":
                require(number == len(shots), "wall must close the film")
                require(not precision and select is None, "a strict selection cannot include a wall")
            if "craft" in shot:
                require(precision, "craft requires precision")
                link = check_craft(shot["craft"], number)
                if link is not None:
                    callbacks.append({
                        "fromShot": link, "toShot": number, "motif": shot["craft"]["motif"],
                        "fromFrame": starts[link - 1], "toFrame": cursor,
                    })
            previous_end = check_transition(shot, previous_end)
            require(sfx in ("none", "wave", "shutter", "bell", "bird", "drop", "sweep"), "unknown sound")
            if sfx != "none" and plan["sound"]["ambience"]:
                events.extend({"shot": number, "sfx": sfx, "frame": frame}
                              for frame in foley_frames(shot, precision))
            if "caption" in shot:
                holds.append({"shot": number, "intervalMinusFadesMs": caption_hold(shot)})
            starts.append(cursor)
            cursor = end
        except (ValueError, TypeError, KeyError) as error:
            raise ValueError(f"shot {number} / {error}") from error

    require(cursor == total, "last frame mismatch")
    wall = shots[-1]["effect"] == "wall"
    require(not unused or (c["coverage"] == "highlights" and (precision or wall)),
            "missing primary IDs require precision highlights or highlights with a closing wall")
    primary = [layer["assetId"] for shot in shots for layer in shot["layers"]]
    require(count is None or len(primary) == count, "primary IDs disagree with selection count")
    require(select is None or len(primary) == select, "primary IDs disagree with requested photo count")
    remaining = [asset for asset in ids if asset in unused]
    integer(plan["music"]["tempoBpm"], 60, 160, "tempo")
    cue_frames = plan["music"]["cueFrames"]
    require(isinstance(cue_frames, list) and cue_frames and cue_frames[0] == 0 and
            all(type(f) is int for f in cue_frames) and
            sorted(set(cue_frames)) == cue_frames and set(cue_frames) <= set(starts),
            "music cues must be increasing shot starts from zero")
    if "cues" in plan["music"]:
        cues = plan["music"]["cues"]
        require([cue["startFrame"] for cue in cues] == cue_frames, "music cue mismatch")
        require(all(cue["ambience"] in ("sea", "park", "city", "quiet") for cue in cues), "ambience type")

    return {
        "evidence": "plan only", "reportedSource": plan["source"],
        "seconds": total / 60, "frames": total, "shots": len(shots),
        "assets": len(ids), "primary": len(primary), "primaryIds": primary,
        "wallOnly": remaining if wall else [], "omitted": [] if wall else remaining,
        "callbacks": callbacks,
        "effects": dict(Counter(s["effect"] for s in shots)),
        "transitions": dict(Counter(s["transitionIn"]["kind"] for s in shots[1:])),
        "captionHolds": holds, "plannedFoley": events,
        "playbackPrompts": playback_prompts(shots, len(ids)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--select", type=int, metavar="N",
                        help="check the brief independently, requiring N distinct primary photos and no wall")
    args = parser.parse_args()
    try:
        print(json.dumps(check(json.loads(args.plan.read_text(encoding="utf-8")), args.select), indent=2))
    except (ValueError, KeyError, TypeError, OSError, RecursionError) as error:
        parser.error(str(error))
