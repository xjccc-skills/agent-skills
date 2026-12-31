"""Reference implementation for a synthetic paginated image export."""

from dataclasses import dataclass

MAX_HEIGHT = 4096


@dataclass(frozen=True)
class Block:
    kind: str
    text: str
    height: int


@dataclass(frozen=True)
class Page:
    page_id: str
    filename: str
    blocks: tuple[Block, ...]


@dataclass(frozen=True)
class SharePlan:
    mode: str
    files: tuple[str, ...]


def paginate(blocks, export_id):
    blocks = tuple(blocks)
    if not blocks or any(
        type(block.height) is not int or not 0 < block.height <= MAX_HEIGHT
        for block in blocks
    ):
        raise ValueError("Invalid selection")

    groups = []
    group = []
    used_height = 0
    for block in blocks:
        if used_height + block.height > MAX_HEIGHT:
            groups.append(tuple(group))
            group = []
            used_height = 0
        group.append(block)
        used_height += block.height
    groups.append(tuple(group))

    return tuple(
        Page(f"{export_id}:{number}", f"{export_id}-page-{number:03d}.png", group)
        for number, group in enumerate(groups, 1)
    )


class ExportSession:
    def __init__(self, owner):
        self.owner = owner
        self._next_export = 1
        self.cancel()

    def start(self, blocks):
        export_id = f"export-{self._next_export:04d}"
        pages = paginate(blocks, export_id)
        self._next_export += 1
        self.cancel()
        self.export_id = export_id
        self.pages = pages
        return self.pages

    def cancel(self):
        self.export_id = None
        self.pages = ()
        self.saved_ids = set()
        self.errors = {}

    def switch_owner(self, owner):
        self.cancel()
        self.owner = owner

    def _active(self, owner, export_id):
        return self.export_id is not None and (
            self.owner, self.export_id
        ) == (owner, export_id)

    def accept_receipt(self, owner, export_id, page_id):
        if not self._active(owner, export_id):
            return False
        if not any(page.page_id == page_id for page in self.pages):
            return False
        self.saved_ids.add(page_id)
        self.errors.pop(page_id, None)
        return True

    def save_pending(self, writer):
        owner, export_id = self.owner, self.export_id
        for page in self.pages:
            if not self._active(owner, export_id):
                return
            if page.page_id in self.saved_ids:
                continue
            success = writer(page)
            if not self._active(owner, export_id):
                return
            if not success:
                self.errors[page.page_id] = "save failed"
                return
            self.accept_receipt(owner, export_id, page.page_id)

    def share(self, supports_multiple_files):
        files = tuple(page.filename for page in self.pages)
        if not files:
            return SharePlan("none", ())
        if supports_multiple_files or len(files) == 1:
            return SharePlan("files", files)
        return SharePlan("save-individually", files)
