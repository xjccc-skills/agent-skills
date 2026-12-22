"""Compare a local MP4 to a plan and suggest intervals for human playback."""
import argparse
import json
import subprocess
from collections import deque
from fractions import Fraction
from pathlib import Path

# Decode local movie files only. Never pass model-supplied flags or URLs.
LOCAL = ["-v", "error", "-protocol_whitelist", "file", "-format_whitelist", "mov"]


def metadata(path):
    fields = "codec_type,width,height,avg_frame_rate,start_time,duration,nb_read_frames,channels,sample_rate"
    result = subprocess.run(
        ["ffprobe", *LOCAL, "-count_frames", "-show_entries", "stream=" + fields,
         "-of", "json", "-i", str(path)],
        check=True, capture_output=True, timeout=600,
    )
    if result.stderr:
        raise ValueError("the decoder reported errors")
    return json.loads(result.stdout)["streams"]


def changed_areas(path):
    """Sample every tenth of a second and compare luma 200 ms apart."""
    process = subprocess.Popen(
        ["ffmpeg", "-nostdin", *LOCAL, "-xerror", "-i", str(path), "-map", "0:v:0", "-an",
         "-vf", "fps=10,scale=64:36,format=gray", "-f", "rawvideo", "pipe:1"],
        stdout=subprocess.PIPE,
    )
    with process:
        history = deque(maxlen=3)
        samples = []
        for frame in iter(lambda: process.stdout.read(64 * 36), b""):
            if len(frame) != 64 * 36:
                raise ValueError("incomplete frame")
            history.append(frame)
            if len(history) == 3:
                changed = sum(abs(a - b) > 16 for a, b in zip(history[0], frame))
                samples.append(changed / len(frame))
        if process.wait():
            raise ValueError("motion scan failed")
    return samples


def windows(changes):
    # A two-second window, including the gap between compared frames.
    spans = [(sum(changes[i:i + 19]) / 19, i) for i in range(len(changes) - 18)]
    if not spans:
        return {}
    return {label: {"from": i / 10, "to": (i + 20) / 10, "meanArea": round(mean, 4)}
            for label, (mean, i) in (("quiet", min(spans)), ("busy", max(spans)))}


def technical(plan, streams):
    t, sound = plan["timeline"], plan["sound"]
    frames, fps = t["totalFrames"], t["fps"]
    if type(fps) is not int or not 1 <= fps <= 240 or type(frames) is not int or frames < 1:
        raise ValueError("invalid planned frame rate or frame count")
    videos = [s for s in streams if s["codec_type"] == "video"]
    audio = [s for s in streams if s["codec_type"] == "audio"]
    if len(videos) != 1:
        raise ValueError("expected one video stream")
    v = videos[0]
    if sound["music"] not in ("smart", "none", "custom") or type(sound["ambience"]) is not bool:
        raise ValueError("invalid sound settings")
    expected_audio = sound["music"] != "none" or sound["ambience"]
    checks = {
        "dimensions": (v["width"], v["height"]) == (t["width"], t["height"]),
        "fps": abs(Fraction(v["avg_frame_rate"]) - fps) < 0.001,
        "frames": int(v["nb_read_frames"]) == frames,
        "duration": abs(float(v["duration"]) - frames / fps) <= 1 / fps,
        "audioTracks": len(audio) == int(expected_audio),
    }
    if audio:
        checks["audioStart"] = abs(float(audio[0]["start_time"]) - float(v["start_time"])) <= 1 / fps
        checks["audioLength"] = abs(float(audio[0]["duration"]) - frames / fps) <= 0.08
    return {"evidence": "technical", "streams": streams, "checks": checks,
            "unchecked": ["framing", "readability", "pace", "audio_sync", "playback"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("video", type=Path)
    parser.add_argument("--pace", action="store_true", help="decode again to locate contrasting intervals")
    args = parser.parse_args()
    if not args.video.is_file() or not args.plan.is_file():
        parser.error("use local files")
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        movie = args.video.resolve()
        report = technical(plan, metadata(movie))
        if args.pace:
            report["playbackSuggestions"] = windows(changed_areas(movie))
        print(json.dumps(report, indent=2))
        if not all(report["checks"].values()):
            raise SystemExit(1)
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError, RecursionError, subprocess.SubprocessError) as error:
        parser.error(str(error))
