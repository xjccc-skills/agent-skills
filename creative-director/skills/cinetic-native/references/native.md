# Pinned native execution and iteration

Source: [Leonxlnx/cinetic](https://github.com/Leonxlnx/cinetic/tree/3f7836b6b7b49f09c4b9768d8930b1ca8004164b), commit `3f7836b6b7b49f09c4b9768d8930b1ca8004164b`.
The complete recursive upstream tree returned 451 blobs and was not truncated. The source manifest records the entire Studio subtree (25 files) and Remotion Cinetic subtree (372 files, 4,004,616 bytes). The Studio subtree is vendored byte-for-byte with LICENSE.txt, original metadata, HTML review panels, references, catalog and Python tools. Reproducible verification uses Git blob SHA-1 and byte length at the exact commit; this is source identity, not a security endorsement. No upstream installation script was executed. The upstream repository's unrelated examples, videos, branding, CI and documentation are not copied.

## Choose an engine deliberately

| Engine | Source | Runtime |
| --- | --- | --- |
| Creative Director | Our independent generic 2.0 editorial workflow | Existing local tooling |
| Cinetic Studio v3 | Full pinned source in the plugin's vendor/cinetic-studio | Python, NumPy, SciPy, OpenCV, Skia, uharfbuzz, FFmpeg/ffprobe; approved local fonts and audio and suitable renderer |
| Cinetic Remotion v2 | Exact pinned source inventory; not redistributed | Node 22+, matching installed lockfile dependencies, Remotion/Chromium and FFmpeg 6+; local approved assets |

The Remotion kit includes owner-supplied trademarks, mixed-license marks and separate credits. Its source is not bundled. If the user separately obtains the exact upstream commit from its official source, point `--source` to its local `skills/cinetic` directory; read the upstream original SKILL.md after verification. Never auto-clone, install, launch browser downloads, or fetch music/brand marks. The kit's new-film helper has an installation default; for offline use choose its `--no-install` option only after reviewing the exact script. Verify each project's asset licenses separately. The catalog is metadata, not audio media.

Install this entry as part of the entire Creative Director plugin; a standalone copy of only this skill would omit the pinned vendor. Run the preflight offline using the same interpreter/runtime that would produce the project. It checks exact source tree, length and Git blob identity, required imports or Node dependency presence and media tools. Remotion additionally checks lockfile declared dependency versions against installed top-level versions; this is not full transitive binary/Chromium verification, so its render gate remains unverified. The report is a diagnostic, never an approval or automatic install. Source hash mismatch, missing runtime, and unverified rendering are separate states. Even after a passing preflight, do not start native production before an actual isolated renderer/helper smoke, and separate output quality acceptance is required.

For an upstream upgrade: review the complete tree and licenses, regenerate the inventory from the precise commit, verify every copied byte, run the offline tests and native smoke in the provisioned environment. Keep upstream snapshots pristine, record changes to our separate adapter and compare actual reviewed outputs using the same authorized assets. Run the small offline helper exercise with `python3 -B creative-director/examples/native_smoke.py` from the repository root. It uses synthetic bars and a tone to test the original review and tempo tools, not the full renderer. No relay, media upload, paid request or production configuration is performed by this plugin update.
