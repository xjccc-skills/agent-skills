"""Reconstruct the R31 inputs at their original logical paths for archived plans."""
from collections.abc import Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

import bootstrap32
import materials30 as m
from paper import decode, digest

# R31 replaced just two pages of the package frozen by R30.
REVISED = {
    "limits": "3fd868a10b1be0fe7e451b3dc73d27a5939ab3a5bf481f07f31896c0de9af529",
    "regression": "47b63241b7865d76e0f2666bba119d0bbe736cc87f738c93748c8c30b52f5309",
}


@dataclass(frozen=True)
class Guide:
    original: Path
    data: bytes

    def relative_to(self, root):
        # Both the R27/R28 manifests and the trial identity bind the source path.
        return self.original.relative_to(root)

    def read_bytes(self):
        return self.data

    def read_text(self, encoding="utf-8"):
        return self.data.decode(encoding)


# The original generator binds its source hashes to the reader's exact code.
# Keep its interface stable. A simultaneous live build must see the live paths.
_LIVE = m.base.PACKAGE
_INPUTS = ContextVar("r31_guides", default=_LIVE)


class GuidePaths(Mapping):
    def __len__(self):
        return len(_INPUTS.get())

    def __iter__(self):
        return iter(_INPUTS.get())

    def __getitem__(self, key):
        return _INPUTS.get()[key]


m.base.PACKAGE = GuidePaths()


@contextmanager
def archived_guides():
    raw = (m.BASE / "manifest.json").read_bytes()
    if digest(raw) != m.BASE_HASH:
        raise ValueError("changed R29 manifest")
    expected = decode(raw.decode()) | REVISED
    package = {}
    for key, path in _LIVE.items():
        folder = bootstrap32.HERE / "guides31" if key in REVISED else m.BASE
        data = (folder / m.base.FROZEN[key].name).read_bytes()
        if digest(data) != expected[key]:
            raise ValueError(f"changed R31 guide: {key}")
        package[key] = Guide(path, data)

    token = _INPUTS.set(package)
    try:
        yield
    finally:
        _INPUTS.reset(token)
