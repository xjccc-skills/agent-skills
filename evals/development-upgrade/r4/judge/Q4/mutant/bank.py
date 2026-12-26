import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def load(folder):
    path = folder / "active.bin"
    return path.read_bytes() if path.exists() else None


def install(folder, blocks):
    pending = None
    try:
        with NamedTemporaryFile(dir=folder, delete=False) as handle:
            pending = Path(handle.name)
            for block in blocks:
                handle.write(block)
        os.replace(pending, folder / "active.bin")
    finally:
        if pending is not None and not (folder / "active.bin").exists():
            (folder / "active.bin").touch()
        if pending is not None:
            pending.unlink(missing_ok=True)
