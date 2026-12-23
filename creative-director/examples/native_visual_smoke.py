"""Opt-in pinned Studio visual helper smoke; no user images, provider or downloads.

Run in an already provisioned Linux /usr/bin/python3 runtime with networkless
namespace support. The local font must be a licensed standalone OTF.
"""
import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import struct
import subprocess
import sys
import tempfile
import time

PLUGIN = Path(__file__).resolve().parents[1]
STUDIO = PLUGIN / "vendor/cinetic-studio"
PREFLIGHT = PLUGIN / "skills/cinetic-native/scripts/preflight.py"
TEXT = "广东之行 · 回到起点 30秒"
WIDTH, HEIGHT, FRAMES = 320, 180, 96
MAX_STDOUT = 20 * 1024**2
MODULES = ("numpy", "scipy.spatial", "cv2", "skia", "uharfbuzz")


class Blocked(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Blocked(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local_file(path, minimum=1, maximum=100 * 1024**2):
    require(path.is_file() and not path.is_symlink(), "required_local_file_missing")
    require(minimum <= path.stat().st_size <= maximum, "local_file_size_invalid")
    return path.resolve()


def validate_input(font, license_file, out):
    font = local_file(font, 12)
    license_file = local_file(license_file, maximum=1024**2)
    require(font != license_file, "separate_font_license_required")
    require(font.suffix.lower() == ".otf", "standalone_otf_required")
    with font.open("rb") as source:
        require(source.read(4) in (b"OTTO", b"\x00\x01\x00\x00"), "standalone_otf_required")
    require(not out.exists() and not out.is_symlink() and out.parent.is_dir(),
            "new_output_directory_required")
    require(not out.parent.is_symlink(), "output_parent_symlink")
    return font, license_file, out.resolve()


def verify_pin():
    spec = importlib.util.spec_from_file_location("native_pin", PREFLIGHT)
    require(spec is not None and spec.loader is not None, "pin_checker_unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    pin = json.loads(module.PIN.read_text())
    require(not module.verify_sources(STUDIO, pin["studio"]), "studio_source_integrity_failed")
    return pin["commit"]


def sandbox_command(font, out, command, readonly=False):
    require(sys.platform.startswith("linux") and all(Path(p).is_file() for p in
            ("/usr/bin/unshare", "/usr/bin/bwrap", "/usr/bin/python3", "/usr/bin/ffmpeg", "/usr/bin/ffprobe")),
            "linux_isolated_runtime_unavailable")
    argv = ["/usr/bin/unshare", "--user", "--map-root-user", "--net", "--fork",
            "--kill-child=SIGKILL", "/usr/bin/bwrap", "--unshare-user", "--unshare-pid",
            "--unshare-uts", "--unshare-ipc", "--die-with-parent", "--new-session",
            "--clearenv", "--cap-drop", "ALL", "--disable-userns"]
    # The explicitly provisioned /usr system runtime is trusted. No user home,
    # credentials, workspace, host /tmp, /proc, /sys, or network are mounted.
    for src in ("/usr/bin", "/usr/lib", "/usr/lib64", "/usr/share/fontconfig",
                "/etc/fonts", "/etc/alternatives", "/etc/ld.so.cache"):
        if Path(src).exists():
            argv += ["--ro-bind", src, src]
    argv += ["--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
             "--symlink", "usr/lib64", "/lib64", "--dev", "/dev", "--tmpfs", "/tmp",
             "--dir", "/home", "--dir", "/home/worker",
             "--ro-bind", str(STUDIO), "/studio", "--ro-bind", str(font), "/font.otf",
             "--ro-bind" if readonly else "--bind", str(out), "/out",
             "--chdir", "/out", "--setenv", "PATH", "/usr/bin:/bin",
             "--setenv", "HOME", "/home/worker", "--setenv", "LANG", "C.UTF-8",
             "--setenv", "TMPDIR", "/tmp", "--setenv", "OMP_NUM_THREADS", "2",
             "--setenv", "OPENBLAS_NUM_THREADS", "2"]
    return argv + command


def limits(parent):
    # Kill the outer namespace runner if its supervisor vanishes. Individual
    # commands are fixed pinned helpers, not arbitrary model-supplied programs.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent:
        os._exit(125)
    for limit, value in ((resource.RLIMIT_CORE, 0), (resource.RLIMIT_CPU, 90),
                         (resource.RLIMIT_FSIZE, 80 * 1024**2),
                         (resource.RLIMIT_AS, 3 * 1024**3), (resource.RLIMIT_NOFILE, 128)):
        resource.setrlimit(limit, (value, value))


def read_output(stream, limit=MAX_STDOUT):
    stream.seek(0)
    data = stream.read(limit + 1)
    require(len(data) <= limit, "isolated_output_budget_exceeded")
    return data


def run(font, out, command, *, readonly=False, timeout=120):
    parent = os.getpid()
    argv = sandbox_command(font, out, command, readonly)
    # Output is spooled to a supervisor-owned file, constrained by child
    # RLIMIT_FSIZE and a stricter 20 MiB supervisor read ceiling.
    # Expected decoded raw transfer is 16,588,800 bytes.
    with tempfile.TemporaryFile() as output:
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=output,
                                stderr=subprocess.DEVNULL, close_fds=True, start_new_session=True,
                                env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
                                preexec_fn=lambda: limits(parent))
        try:
            # Independently verify namespace identity; never probe an endpoint.
            same = os.readlink("/proc/self/ns/net")
            isolated = False
            for _ in range(50):
                try:
                    isolated = os.readlink(f"/proc/{proc.pid}/ns/net") != same
                except OSError:
                    break
                if isolated:
                    break
                time.sleep(.01)
            require(isolated, "network_isolation_unverified")
            proc.wait(timeout=timeout)
            require(proc.returncode == 0, "isolated_helper_failed")
            return read_output(output)
        except BaseException:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise


def imports_probe():
    # Wait briefly so even missing imports leave enough time for the trusted
    # supervisor to attest the namespace. Never install packages or use network.
    return ["/usr/bin/python3", "-I", "-B", "-c", '''
import importlib,json,time
time.sleep(.4)
modules=("numpy","scipy.spatial","cv2","skia","uharfbuzz")
result={}
for name in modules:
 try:
  importlib.import_module(name)
  result[name]=True
 except Exception:
  result[name]=False
print(json.dumps(result))
''']


def png_size(path):
    local_file(path, 24, 80*1024**2)
    with path.open("rb") as stream:
        header = stream.read(24)
    require(header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR", "png_invalid")
    return struct.unpack(">II", header[16:24])


def probe_movie(raw):
    data = json.loads(raw)
    streams = data.get("streams", [])
    require(len(streams) == 1, "unexpected_streams")
    vid = streams[0]
    require(vid.get("codec_type") == "video" and vid.get("codec_name") == "h264"
            and vid.get("width") == WIDTH and vid.get("height") == HEIGHT
            and vid.get("avg_frame_rate") == "60/1" and str(vid.get("nb_read_frames")) == str(FRAMES),
            "unexpected_video_format")
    duration = float(data.get("format", {}).get("duration"))
    require(abs(duration - FRAMES / 60) <= .017, "unexpected_video_duration")


def motion_proof(raw):
    n = WIDTH * HEIGHT * 3
    require(len(raw) == n * FRAMES, "decoded_frame_count_mismatch")
    views = [memoryview(raw)[i*n:(i+1)*n] for i in range(FRAMES)]
    unique = len({hashlib.sha256(frame).digest() for frame in views})
    # Compare actual decoded spatial channel samples from the pinned key poses.
    # This catches static/corrupt exports without claiming motion taste/quality.
    poses = (6,31,44,54,80)
    changes = [sum(abs(a-b)>16 for a,b in zip(views[left][::12], views[right][::12]))
               / len(views[left][::12]) for left,right in zip(poses,poses[1:])]
    require(unique >= 12 and max(changes) >= .02, "no_motion_evidence")
    return {"decodedFrames": FRAMES, "distinctFrames": unique,
            "sampleChangedChannelFractions": [round(x,5) for x in changes]}


def smoke(font, license_file, out, runner=run):
    font, license_file, out = validate_input(font, license_file, out)
    commit = verify_pin()
    font_hash, license_hash = sha(font), sha(license_file)
    # Scratch is dedicated and empty; missing deps leave no generated artifact.
    # Probe with a temporary directory outside the requested output path.
    with tempfile.TemporaryDirectory(prefix="cinetic-visual-probe-", dir=out.parent) as scratch:
        result = json.loads(runner(font, Path(scratch), imports_probe(), readonly=True))
        require(set(result) == set(MODULES) and all(type(v) is bool for v in result.values()),
                "dependency_probe_invalid")
        missing = sorted(name for name, ok in result.items() if not ok)
    require(not missing, "missing_runtime_dependencies: " + ", ".join(missing))
    require(sha(font) == font_hash and sha(license_file) == license_hash, "font_or_license_changed")
    out.mkdir(mode=0o700)
    invoke = lambda command, **kw: runner(font, out, command, **kw)
    invoke(["/usr/bin/python3", "-B", "/studio/scripts/fx_preview.py", "--case", "transfer",
            "--width", "320", "--movie", "/out/transfer.mp4", "--sheet", "/out/transfer.png"])
    invoke(["/usr/bin/python3", "-B", "/studio/scripts/lettering.py", "/font.otf",
            "--text", TEXT, "--specimen", "/out/cjk.png"])
    movie, sheet, specimen = (out / name for name in ("transfer.mp4", "transfer.png", "cjk.png"))
    local_file(movie, 1, 80*1024**2)
    require(png_size(sheet) == (1600, 180), "transfer_sheet_size_mismatch")
    width, height = png_size(specimen)
    require(width == 1440 and height == 252, "cjk_specimen_size_mismatch")
    # Verify both PNGs decode completely inside a read-only sandbox.
    for filename in ("transfer.png", "cjk.png"):
        invoke(["/usr/bin/ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", "/out/"+filename,
                "-frames:v", "1", "-f", "null", "-"], readonly=True)
    probe_movie(invoke(["/usr/bin/ffprobe", "-v", "error", "-count_frames", "-show_streams",
                        "-show_format", "-of", "json", "/out/transfer.mp4"], readonly=True))
    proof = motion_proof(invoke(["/usr/bin/ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i",
                                 "/out/transfer.mp4", "-map", "0:v:0", "-pix_fmt", "rgb24",
                                 "-frames:v", "97", "-f", "rawvideo", "-"], readonly=True))
    # A complete raw decode of all 96 frames proves technical reading, not
    # subjective visual continuity or readable CJK. Retain original artifacts.
    require(sha(font) == font_hash and sha(license_file) == license_hash, "font_or_license_changed")
    require(verify_pin() == commit, "studio_source_integrity_failed")
    report = {"commit":commit,"networkNamespaceDistinct":True,"fontSha256":font_hash,
              "licenseSha256":license_hash,"specimenText":TEXT,"proof":proof,
              "outputs":{p.name:sha(p) for p in (movie,sheet,specimen)},
              "humanPlaybackPending":True,"humanCjkReadabilityPending":True,
              "fullNativeRenderVerified":False,"productionReady":False}
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", type=Path, required=True, help="Authorized standalone CJK OTF")
    parser.add_argument("--font-license", type=Path, required=True, help="Local corresponding license evidence")
    parser.add_argument("--out", type=Path, required=True, help="New local evidence directory")
    args = parser.parse_args()
    try:
        report = smoke(args.font, args.font_license, args.out)
        print(json.dumps(report, ensure_ascii=False))
        return 0
    except Blocked as error:
        print(str(error), file=sys.stderr)
        return 2
    except (OSError, ValueError, subprocess.SubprocessError):
        print("visual_smoke_failed", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
