"""Predeclare blind schedules and bind all trial materials before issuing any requests."""

from bootstrap29 import HERE
import materials28 as prior
from paper import ROOT, decode, digest, encode

ARMS = {**prior.ARMS, "main": "ABVC"}
BASE = HERE / "baseline"
BASE_HASH = "1a415cb54683f041dcc24e5ff89f94feec89610b30cd6027a74673c9cff31239"


class Book(prior.Book):
    """Preserve R27 (B) and add the original f65fc7a guides (V)."""

    def __init__(self, config):
        super().__init__(config)
        if config["study"] != "main":
            return
        manifest = (BASE / "manifest.json").read_bytes()
        if digest(manifest) != BASE_HASH:
            raise ValueError("changed R28 manifest")
        files = decode(manifest.decode())["files"]
        for key, source in prior.PACKAGE.items():
            path = BASE / prior.FROZEN[key].name
            raw = path.read_bytes()
            if files[path.name] != dict(source=source.relative_to(ROOT).as_posix(), sha256=digest(raw)):
                raise ValueError("changed R28 baseline")
            self.guides["V", key] = raw.decode().strip()
            self.hashes[path.relative_to(ROOT).as_posix()] = digest(raw)


def schedule(cfg):
    """Rotate four subjects over four positions. Reverse the first mode on each round."""
    stage = cfg["stage"]
    arms = "A" if stage == "check" else ARMS[cfg["study"]]
    modes = prior.MODES[cfg["mode"]]
    seed = int(cfg["seed"], 16)
    # Balanced crossover: over four rounds each arm follows every other arm once.
    offsets = (0, 1, 3, 2) if len(arms) == 4 else range(len(arms))
    for i, model in enumerate(cfg["models"]):
        for k in range(cfg["repeats"]):
            for j, task in enumerate(cfg["tasks"]):
                shift = seed + i + j + k
                order = modes if (shift + j // 2 + k // 4) % 2 else modes[::-1]
                for block, mode in enumerate(order, 1):
                    for position, offset in enumerate(offsets, 1):
                        yield dict(model=model, task=task, repeat=k + 1, arm=arms[(shift + offset) % len(arms)],
                                   mode=mode, position=position, block=block)


def sources(book):
    files = dict(book.hashes, r27_manifest=prior.BASE_HASH, r28_manifest=BASE_HASH)
    for n in range(20, 30):
        for path in (HERE.parent / f"r{n}").glob("*.py"):
            if not path.name.startswith("test_"):
                files[path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
    files[prior.SCRIPT.relative_to(ROOT).as_posix()] = digest(prior.SCRIPT.read_bytes())
    files.update({"task/" + t: digest(text.encode()) for t, text in book.text.items()})
    return files


def build(cfg):
    prior.validate(cfg)
    book = Book(cfg)
    files = sources(book)
    identity = digest(encode([cfg, files]).encode())
    papers, trials, controls = {}, [], {}
    for row in schedule(cfg):
        key = digest(encode([identity, row]).encode())[:20]
        if key in papers:
            raise ValueError("duplicate blind ID")
        paper = book.opening(row)
        papers[key] = paper
        item = dict(row, id=key, paper=paper.metadata(), reuse_of=None)
        trials.append(item)
        # Only the public A control can be shared, within one quick pair.
        if cfg["quick"] and row["arm"] == "A":
            pair = row["model"], row["task"], row["repeat"]
            other = controls.setdefault(pair, item)
            if item is not other:
                if paper != papers[other["id"]] or book.offered(item) or book.offered(other):
                    raise ValueError("different public controls")
                fixed, ref = (item, other) if row["mode"] == "fixed" else (other, item)
                ref["reuse_of"] = fixed["id"]
    plan = dict(version=29, config=cfg, sources=files, trials=trials)
    plan["fingerprint"] = digest(encode(plan).encode())
    return plan, book, papers


# Additional formulations of bounded arithmetic, state, review, scope and integration work.
# Existing task contracts make results directly comparable with the full battery.
CORE = [
    "plus-money1", "plus-money2", "plus-money3", "plus-money4", "hard-money4", "edge-money4",
    "new-async2", "plus-async2", "hard-async1", "edge-async1",
    "new-review2", "plus-review3", "hard-review1", "edge-review3",
    "next-simple1", "next-proof3", "hard-proof1", "plus-repo2",
    "eng1", "eng5", "eng9", "eng13", "eng18", "eng21",
]
PROFILES = {
    "check": (), "quick": ("focus",), "core": ("core",), "main": ("main",),
    "impact": ("impact",), "read": ("open", "guarded"),
    "full": ("main", "impact", "open", "guarded"),
    "all": ("focus", "core", "main", "impact", "open", "guarded"),
}


def stages(run):
    from preflight29 import CHECK_TASKS, TOOL_TASKS
    common = run["common"]
    tasks = dict(check=CHECK_TASKS, tools=TOOL_TASKS, focus=prior.SUITES["focus"], core=CORE,
                 main=prior.SUITES["all"], impact=prior.IMPACT, open=list(prior.PROBES), guarded=list(prior.PROBES))
    if (run["reader"] not in ("local", "tool") or type(run["tools"]) is not bool
            or (run["tools"] and common["host"] == "command")
            or (not run["tools"] and (run["profile"] == "read" or run["reader"] == "tool"))):
        raise ValueError("read studies and tool reader require a native tool host")
    for stage in ("check", "tools", *PROFILES[run["profile"]]):
        probe = stage in ("tools", "open", "guarded")
        if probe and not run["tools"]:
            continue
        repeats = 1
        if not probe and stage != "check":
            repeats = run["focus_rounds"] if stage == "focus" else run["rounds"]
        seed = digest(encode([run["seed"], stage]).encode())[:16]
        cfg = dict(common, stage=stage, seed=seed, tasks=tasks[stage], repeats=repeats,
                   study="probe" if probe else "impact" if stage == "impact" else "main",
                   mode="demand" if probe else "fixed" if stage == "check" else "both",
                   reader="tool" if probe else "local" if stage == "check" else run["reader"],
                   quick=stage == "focus", guarded=stage == "guarded", retry=not probe)
        prior.validate(cfg)
        yield cfg


def budget(run, *, per_model_only=False):
    per_model = attempts = 0
    for cfg in stages(run):
        count = len(cfg["tasks"]) * cfg["repeats"]
        if cfg["stage"] != "check":
            count *= len(ARMS[cfg["study"]]) * len(prior.MODES[cfg["mode"]]) - int(cfg["quick"])
        per_model += count
        attempts += count * (1 + cfg["retry"])
        print(cfg["stage"], "per model:", count, "first,", count * (1 + cfg["retry"]), "max attempts")
    names = run["common"]["models"]
    print("Per model:", per_model, "first,", attempts, "max attempts")
    if per_model_only:
        print("Offline estimate. Use --models or discover a host catalog for the total.")
        return per_model, attempts
    print("Models:", *names)
    print("Total:", per_model * len(names), "first,", attempts * len(names),
          "max attempts. Additional tool turns may consume tokens.", flush=True)
    return per_model, attempts
