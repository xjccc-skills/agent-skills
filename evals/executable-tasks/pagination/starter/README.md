# Synthetic selection export

Repair `domain.py` only. Run `python3 -B -m unittest discover -p 'test_*.py'` in this directory. The public tests check the basic path; reviewer tests separately check regressions against the contract below. Do not change tests or add dependencies.

## Contract

This is a local state and content-order simulation, not a renderer or native share sheet. There is no network, real image file, account, or device access.

- A selection is a nonempty sequence of `Block(kind, text, height)`, where each height is a positive integer no larger than `MAX_HEIGHT` (4096). Kinds identify text, code, or an image marker. Reject invalid selections with `ValueError` and leave existing state unchanged. Paginate greedily by total block height; retain every block in order, exactly including code indentation and image markers. A short selection remains one page. Every page has a unique nonempty ID and a distinct `.png` file name across exports within this controller's lifetime. IDs/names remain stable throughout retries of that export.
- `ExportSession(owner)` holds the current owner's state. `start(blocks)` begins a new export and returns its pages; the previous preview, receipt, and error state are discarded. `pages`, `saved_ids` and `errors` expose the active preview, confirmed saved IDs and per-page known save failures.
- `save_pending(writer)` invokes the supplied synthetic writer once for each currently unsaved page in order. The writer receives a `Page`: `True` means the exact file was saved, and `False` is a known failure with no file written (not an uncertain real-world outcome). Stop at the first failure, keep the preview, then retry from the first unsaved page. A successful receipt removes that page's old error. Never write a previously confirmed page again on retry.
- `accept_receipt(owner, export_id, page_id)` accepts only a current owner, current export ID and existing page ID, returns whether accepted, and records confirmation idempotently. On stale or invalid receipt, return `False` with no changes.
- `cancel()` clears the active export, preview, confirmations and cached errors; it does not delete previously saved files. `switch_owner(owner)` changes identity and clears the old active state. Old receipts must not reappear even if the same owner later reopens an export; a writer callback which changes identity/cancels during saving must not publish stale receipts or continue the old job.
- `share(supports_multiple_files)` returns a `SharePlan(mode, files)` containing all planned image filenames in order. Use mode `files` for a single image or when multi-file sharing is supported, otherwise `save-individually`. No URL fallback. If no active preview, return mode `none` and no files.

The real Web/App rendering, widget lifetime, iPhone/Android platform sharing and system file I/O need their own tests; this fixture cannot verify them.
