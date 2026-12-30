"""End-to-end runs use synthetic turns. No credentials or model calls."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import r30
import adapter30
import materials30 as m
from paper import encode, decode
from records23 import load
from test_runner28 import answer, from_csv
from test_adapter28 import review_trace, stream


def response(args, prompt, diag, cfg, model):
    trace = review_trace()
    trace[-2]["item"]["text"] = (encode(dict(answer={}, ready=True)) if cfg["study"] == "probe"
                                    else answer(cfg["task"]))
    return stream(trace)


class Interface(TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "study"
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.catalog = self.enterContext(patch("adapter30.catalog", return_value=("client", {"one": {}, "two": {}})))
        self.enterContext(patch("adapter30._version", return_value="client"))
        self.turn = self.enterContext(patch("adapter30.codex_cli", side_effect=response))

    def run_model(self, *extra):
        return r30.main(["run", "--models", "one", "--out", str(self.out), *extra])

    def test_budget(self):
        for name, n in [("pilot", 24), ("check", 3), ("format", 27), ("main", 1383),
                        ("impact", 195), ("controls", 387), ("read", 885), ("all", 3141)]:
            args = r30.arguments(["budget", "--profile", name, "--models", "one", "--offline"])
            self.assertEqual(m.budget(r30.configure(args)), (n, n))
        self.catalog.assert_not_called()
        r30.main(["budget", "--all"])
        self.assertIn("Total: 48 first", self.log.getvalue())
        self.catalog.assert_called_once_with("codex", None)
        self.turn.assert_not_called()

    def test_pilot_roundtrip_and_no_hidden_inference(self):
        self.assertEqual(self.run_model(), 0)
        self.assertEqual(self.turn.call_count, 24)
        stats = from_csv(self.out, "models")
        self.assertEqual([s["complete"] for s in stats if s["rule"] == "status"], ["3", "7", "7", "7"])
        self.assertEqual(len(from_csv(self.out, "pairs")), 6)
        root = load(self.out / "manifest.json")["root"]
        target = self.out / "REPORT.md"
        expected = target.read_bytes()
        target.write_text("stale")
        self.catalog.reset_mock()
        r30.main(["pack", str(self.out), "--expect-root", root])
        self.assertEqual(target.read_bytes(), expected)
        with ZipFile(self.out.with_suffix(".zip")) as archive:
            archive.extractall(self.out.parent / "copy")
        r30.main(["score", str(self.out.parent / "copy"), "--expect-root", root])
        self.assertEqual((self.out.parent / "copy" / "REPORT.md").read_bytes(), expected)
        self.catalog.assert_not_called()
        self.assertEqual(self.turn.call_count, 24)

    def test_format(self):
        self.assertEqual(self.run_model("--profile", "format"), 0)
        self.assertEqual(self.turn.call_count, 27)
        for task in m.FORMAT_TASKS:
            rows = [r for r in from_csv(self.out, "scores") if r["task"] == task]
            self.assertEqual(len({r["input_sha256"] for r in rows}), 3)
            self.assertEqual({r["first_guide_bytes"] for r in rows}, {"0"})
            self.assertEqual({r["complete"] for r in rows}, {"1"})

    def test_impact(self):
        self.assertEqual(self.run_model("--profile", "impact"), 0)
        self.assertEqual(self.turn.call_count, 195)
        effects = [p for p in from_csv(self.out, "pairs") if p["removed"] and p["rule"] == "status"]
        self.assertEqual([p["pairs"] for p in effects], ["24"] * 6)

    def test_full_schedule_offline(self):
        import guide_server24 as server
        from test_native24 import START, OPEN, CLOSE, END, MESSAGE

        def simulate(args, prompt, diag, cfg, model):
            task = cfg["task"]
            context = next((s for s in args if s.startswith("mcp_servers.guides.args=")), None)
            if not context:
                return response(args, prompt, diag, cfg, model)
            folder = Path(decode(context.split("=", 1)[1])[-1]).parent
            pages = load(folder / "pages.json")
            is_probe = cfg["study"] == "probe"
            keys = list(m.base.expected(task)) if is_probe else ["handoff"]
            if cfg["stage"] == "transfer" and task == "eng1":
                keys = ["limits"]  # Correct answer despite a wrong page never earns a read.
            entries = [[], keys] if keys else [[]]
            (folder / "reads.jsonl").write_text("".join(encode(e) + "\n" for e in entries))
            calls = []
            if keys:
                arguments = dict(pages=keys)
                result = dict(content=server.content(keys, pages))
                calls = [dict(OPEN, item=dict(OPEN["item"], arguments=arguments)),
                         dict(CLOSE, item=dict(CLOSE["item"], arguments=arguments, result=result))]
            if is_probe:
                raw = encode(dict(answer={k: pages[k].split()[-1] for k in keys}, ready=True))
            else:
                raw = answer(task)
            return stream([*START, *calls, dict(MESSAGE, item=dict(MESSAGE["item"], text=raw)), END])

        self.turn.side_effect = simulate
        self.assertEqual(self.run_model("--profile", "all"), 0)
        self.assertEqual(self.turn.call_count, 3141)
        rows = from_csv(self.out, "scores")
        self.assertTrue(all(r["complete"] == "1" for r in rows))
        reads = [r for r in rows if r["stage"] == "transfer" and r["mode"] == "demand"]
        self.assertEqual([r["read_state"] for r in reads], ["read"] * 6)
        effect, = [r for r in from_csv(self.out, "models") if r["stage"] == "transfer"
                   and r["mode"] == "demand" and r["rule"] == "status"]
        self.assertEqual([effect[k] for k in ("complete", "contract_read", "read_complete")], ["6", "5", "5"])


class Catalog(TestCase):
    def test_official_metadata_excludes_hidden_and_unrelated_records(self):
        entry = dict(slug="visible", visibility="list", supported_in_api=True,
                     supported_reasoning_levels=[dict(effort="standard")])
        items = [entry, dict(entry, slug="hidden", visibility="hide"),
                 dict(entry, slug="unrelated", supported_reasoning_levels=None)]
        result = CompletedProcess([], 0, encode(dict(models=items)), "")
        with patch("adapter30._version", return_value="v"), patch("adapter30._metadata", return_value=result) as metadata:
            args = r30.arguments(["run", "--models", "visible", "--effort", "standard"])
            selected, env = adapter30.select(args, False)
            self.assertEqual(selected, ["visible"])
            self.assertEqual(env["auth"], "chatgpt")
            self.assertNotIn("--bundled", metadata.call_args.args)
            self.assertIn(adapter30.PROVIDER, metadata.call_args.args)
            args.effort = "not-advertised"
            with self.assertRaises(adapter30.Unavailable):
                adapter30.select(args, False)

    def test_fail_closed_on_account_or_version_change(self):
        api = CompletedProcess([], 0, "", "Logged in using an API key")
        with patch("adapter30._metadata", return_value=api):
            with self.assertRaisesRegex(ValueError, "ChatGPT"):
                adapter30.catalog("codex")
        env = dict(auth="chatgpt", version="v1", provider=adapter30.PROVIDER, selected={"one": {}})
        with patch("adapter30._version", return_value="v2"), self.assertRaisesRegex(ValueError, "changed"):
            adapter30.verify(dict(host="codex", models=["one"], environment=env), "one")

    def test_local_is_opt_in_and_filters_before_show(self):
        meta = {"model_info": {"general.architecture": "a"}, "capabilities": ["completion"]}

        def api(route, payload=None):
            if route == "version":
                return dict(version="v1")
            if route == "tags":
                return dict(models=[dict(name=n, digest="a" * 64) for n in ("other", "one")])
            self.assertEqual(payload, {"model": "one"})
            return meta

        with patch("hosts.api", side_effect=api):
            args = r30.arguments(["run", "--host", "ollama", "--models", "one"])
            self.assertEqual(adapter30.select(args, False)[0], ["one"])
            with self.assertRaisesRegex(adapter30.Unavailable, "tool"):
                adapter30.select(args, True)

    def test_official_account_denial_does_not_hide_other_models(self):
        out = Path(self.enterContext(TemporaryDirectory())) / "matrix"
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch("adapter30._version", return_value="v"))
        self.enterContext(patch("adapter30.catalog", return_value=("v", {"locked": {}, "open": {}})))
        tasks = iter(m.CHECK_TASKS)
        self.enterContext(patch("r30.revision", return_value={}))

        def send(args, **kwargs):
            if "locked" in args:
                denial = dict(type="turn.failed", error=dict(code="model_access_denied"))
                return CompletedProcess(args, 1, encode(denial), "")
            payload = response(args, None, {}, dict(task=next(tasks), study="main"), "open")
            return CompletedProcess(args, 0, payload, "")

        with patch("subprocess.run", side_effect=send) as cli:
            self.assertEqual(r30.main(["run", "--profile", "check", "--all", "--out", str(out)]), 1)
            self.assertEqual(cli.call_count, 4)
        self.assertEqual([r["state"] for r in from_csv(out, "index")], ["unavailable", "sealed"])
        self.assertEqual(len(list((out / "model-001/check/receipts").glob("*.json"))), 1)
        self.assertEqual([r["model"] for r in from_csv(out, "preflight")], ["open"])
        self.assertTrue(adapter30._denied(encode(dict(type="turn.failed", error=dict(
            message="model not supported for this account")))))
        self.assertFalse(adapter30._denied(encode(dict(type="turn.failed", error=dict(message="timeout")))))


class Materials(TestCase):
    def stage(self, profile, stage):
        args = r30.arguments(["budget", "--offline", "--profile", profile])
        return next(cfg for cfg in m.stages(r30.configure(args)) if cfg["stage"] == stage)

    def test_w_is_original_r29_v_stays_frozen(self):
        cfg = dict(self.stage("main", "main"), reader="tool")
        book = m.Book(cfg)
        old = m.prior.Book(cfg)
        # R29 C read these pages from the working tree. Use their archived bytes after R31.
        manifest = (m.BASE / "manifest.json").read_bytes()
        self.assertEqual(m.digest(manifest), m.BASE_HASH)
        for key in ("limits", "regression"):
            raw = (m.BASE / m.base.FROZEN[key].name).read_bytes()
            self.assertEqual(m.digest(raw), decode(manifest.decode())[key])
            old.guides["C", key] = raw.decode().strip()
        for task in cfg["tasks"]:
            for mode in ("fixed", "demand"):
                for arm, past in (("W", "C"), ("V", "V"), ("B", "B")):
                    row = dict(task=task, arm=arm, mode=mode)
                    original = dict(row, arm=past)
                    self.assertEqual(book.opening(row), old.opening(original))
                    self.assertEqual(book.offered(row), old.offered(original))
                    self.assertEqual(book.choice(row), old.choice(original))

    def test_removal_controls_and_public_contract(self):
        for name in ("length", "topic"):
            cfg = self.stage("controls", name)
            book = m.Book(cfg)
            for row in m.schedule(cfg):
                full = book.opening(dict(row, arm="C"))
                paper = book.opening(row)
                if name == "length":
                    self.assertEqual(len(paper.text.encode()), len(full.text.encode()))
                else:
                    self.assertEqual(paper.entries, full.entries)
        cfg = self.stage("transfer", "transfer")
        book = m.Book(cfg)
        for row in m.schedule(cfg):
            manual = book.guides["C", "handoff"]
            paper = book.opening(row)
            self.assertEqual(manual in paper.text, row["mode"] == "fixed")
            self.assertEqual(manual in book.offered(row).values(), row["mode"] == "demand")
