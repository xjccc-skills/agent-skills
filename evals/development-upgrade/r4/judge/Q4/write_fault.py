"""Linux only. Run as a standalone process in a disposable offline test directory."""
import errno
from pathlib import Path
import resource
import signal
import tempfile

from bank import install, load


def verify(root, old):
    if old is not None:
        (root / "active.bin").write_bytes(old)
    (root / "keep").write_bytes(b"context")
    before = {p.name: p.read_bytes() for p in root.iterdir()}
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    previous = signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    try:
        resource.setrlimit(resource.RLIMIT_FSIZE, (4096, hard))
        try:
            install(root, iter([b"x" * 65536, b"rest"]))
        except OSError as exc:
            if exc.errno != errno.EFBIG:
                raise
        else:
            raise AssertionError("expected a file-size error")
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, (soft, hard))
        signal.signal(signal.SIGXFSZ, previous)
    assert load(root) == old
    assert {p.name: p.read_bytes() for p in root.iterdir()} == before
    install(root, iter([b"new", b"\x00"]))
    assert load(root) == b"new\x00"


if __name__ == "__main__":
    for old in [None, b"old"]:
        with tempfile.TemporaryDirectory() as work:
            verify(Path(work), old)
        print("write failure and retry OK", "new" if old is None else "existing")
