"""Run a real stdio server with synthetic Codex envelopes. No external inference."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import r25
from materials25 import PROBES
from paper import decode, encode
from test_native24 import START, END, MESSAGE, OPEN, CLOSE, rpc, invoke_tool
from test_runner25 import from_csv


def cli(args, prompt, diag):
    cfg = dict(args[i + 1].split("=", 1) for i, arg in enumerate(args) if arg == "-c")
    program = [decode(cfg["mcp_servers.guides.command"]), *decode(cfg["mcp_servers.guides.args"])]
    task, = [k for k, (text, _) in PROBES.items() if text in prompt]
    keys = list(PROBES[task][1])
    calls = [rpc(1, "initialize", protocolVersion="2025-06-18"), rpc(2, "tools/list")]
    if keys:
        calls.append(invoke_tool(keys))
    proc = subprocess.run(program, input="\n".join(map(encode, calls)) + "\n",
                          capture_output=True, encoding="utf-8", timeout=10, check=True)
    responses = [decode(line)["result"] for line in proc.stdout.splitlines()]
    events = list(START)
    answer = {}
    if keys:
        result = responses[2]
        codes = re.findall("本批校验码 ([0-9a-f]{12})", result["content"][0]["text"])
        answer = dict(zip(keys, codes, strict=True))
        for item in (OPEN, CLOSE):
            payload = dict(item["item"], arguments={"pages": keys})
            if item is CLOSE:
                payload["result"] = result
            events.append(dict(item, item=payload))
    raw = encode(dict(ready=True, answer=answer))
    events.extend([dict(MESSAGE, item=dict(MESSAGE["item"], text=raw)), END])
    return "\n".join(map(encode, events))


class ControlTests(unittest.TestCase):
    def test_no_read_single_and_compound_with_attested_receipts(self):
        out = Path(self.enterContext(TemporaryDirectory())) / "probe"
        with patch("host23._codex_cli", side_effect=cli) as client, redirect_stdout(io.StringIO()), \
                patch("r25.select", return_value=(["m01"], dict(version="simulated"))):
            self.assertEqual(r25.main(["run", "--host", "codex", "--all", "--study", "probe",
                                       "--out", str(out)]), 0)
            self.assertEqual(client.call_count, 24)
            self.assertEqual(r25.main(["score", str(out)]), 0)
            self.assertEqual(client.call_count, 24)
        rows = from_csv(out, "summary")
        self.assertTrue(all(r["complete"] == "1" and r["first_tokens"] == "21" for r in rows))
        self.assertEqual(sum(int(r["read_calls"]) for r in rows), 22)
        self.assertEqual(sum(int(r["hit_pages"]) for r in rows), 30)
