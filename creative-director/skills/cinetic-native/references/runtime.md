# Native runtime checks

Use the complete Creative Director plugin. Keep projects and generated caches outside its [pinned source](native.md). Run the selected command from the directory containing this skill's SKILL.md with the interpreter that will run the project.

## Offline preflight

**Studio v3**

```sh
python3 -B scripts/preflight.py studio
```

Use the bundled Studio tree. This adapter probes NumPy, SciPy (scipy.spatial), OpenCV (cv2), skia-python (skia), uharfbuzz, FFmpeg and ffprobe. Both media tools must be version 6 or newer. Run Python helpers with `-B` to keep bytecode out of the verified tree.

**Remotion v2, by explicit request**

```sh
python3 -B scripts/preflight.py remotion --source /absolute/authorized/checkout/skills/cinetic
```

Supply the [pinned revision](native.md) separately. The adapter verifies the exact tree before reading the kit's dependency manifests, then checks installed top-level versions against the lockfile, Node 22+, FFmpeg and ffprobe 6+. Check the full dependency tree and local Chromium separately. Review the kit's new-film helper before use and pass `--no-install` to prevent its default installation. Respect separate licenses and credits for marks and other media.

## Before real media

- Exit 2 with `sourceVerified: false` means the source is missing or differs from the pin. Inspect `sourceErrors` and restore a clean copy. For a failed runtime probe, inspect `dependencies` and `tools` in the intended environment. Do not run unverified upstream code or automatically install packages, download browsers or fetch catalog media.
- Exit 0 means the offline probes passed. The diagnostic always leaves `nativeRenderVerified` and `productionReady` false. Confirm dependency closure, then exercise the actual renderer and required helpers on synthetic inputs in an isolated, network-disabled workspace. Decode and inspect that output before production. Check authorized fonts and audio for this project. A local check does not activate a remote worker.
- For Studio, `python3 -B creative-director/examples/native_smoke.py` from the repository root tests review and tempo helpers with synthetic media. It does not exercise the full renderer. The optional Linux check below covers a different subset. Use isolation appropriate to the actual host for the renderer check.

## Optional Linux helper check

On a separately provisioned **Linux** runtime (system /usr/bin/python3 with the
required imports, FFmpeg and permission to create unshare/bubblewrap
namespaces), select a locally licensed standalone CJK OTF (not TTC). Provide
its matching license evidence in a separate file. Hashes identify the supplied file and evidence, not legal proof. Run from the repository root:

```sh
python3 -B creative-director/examples/native_visual_smoke.py \
  --font /absolute/authorized/CJK.otf \
  --font-license /absolute/authorized/LICENSE.txt \
  --out /absolute/new/evidence-directory
```

This is an opt-in offline acceptance exercise. It verifies the pinned source,
then probes the isolated system runtime, runs original Studio transfer and
lettering helpers, decodes outputs in networkless namespaces, and checks the
96-frame silent transfer and a real CJK specimen. No installation, external
downloads, model service, user photos or provider credentials. A missing import,
font, namespace or failed decode blocks the check; the Mac host itself is not
supported by this strict namespace runner (use an appropriately provisioned
Linux test environment, not a fallback on the same host).

On success, retain `transfer.mp4`, `transfer.png`, `cjk.png` and `report.json`.
Watch the transfer at normal speed and inspect the glyphs and spacing at
the intended size. The report leaves human playback and readability pending.
This exercise checks two helpers. Run the offline failure cases from the
repository root with `python3 -B -m unittest discover -s creative-director/examples -p test_native_visual.py`.
