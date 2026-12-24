"""Run two original Studio helpers on newly generated synthetic local media.

No package installation, network, provider, user material or movie quality claim.
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

STUDIO = Path(__file__).resolve().parents[1] / "vendor/cinetic-studio"


def invoke(args):
    subprocess.run(args, check=True, stdin=subprocess.DEVNULL, timeout=90)


def main():
    with tempfile.TemporaryDirectory(prefix="cinetic-native-smoke-") as directory:
        folder = Path(directory)
        clip = folder / "fixture.mp4"
        intermediate = folder / "encoded.mp4"
        invoke(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                "testsrc2=size=320x180:rate=24:duration=2", "-f", "lavfi", "-i",
                "sine=frequency=440:sample_rate=48000:duration=2", "-c:v", "libx264",
                "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
                "-color_trc", "bt709", "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709", "-movflags", "+write_colr", "-c:a", "aac", "-ac", "2", "-ar", "48000",
                "-shortest", str(intermediate)])
        invoke(["ffmpeg", "-nostdin", "-v", "error", "-i", str(intermediate), "-map", "0",
                "-c", "copy", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-colorspace", "bt709", "-movflags", "+write_colr", str(clip)])
        invoke([sys.executable, "-B", str(STUDIO / "scripts/review.py"), str(clip),
                "--web", "--fps", "24", "--seconds", "2", "--size", "320x180",
                "--out", str(folder / "review")])
        invoke([sys.executable, "-B", str(STUDIO / "scripts/tempo.py"), str(clip),
                "--out", str(folder / "pace.json"), "--tail", "0.2"])
        assert (folder / "pace.json").is_file()
        assert json.loads((folder / "pace.json").read_text())
        assert any((folder / "review").iterdir())
        invoke(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(clip),
                "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"])
    print("PASS: original Studio review/tempo and full synthetic decode; full native runtime remains unverified.")


if __name__ == "__main__":
    main()
