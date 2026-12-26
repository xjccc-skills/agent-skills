import hashlib
import json
import subprocess
import sys
import unittest

from workspace19 import HERE


class Answer(unittest.TestCase):
    def test_frozen_sheet(self):
        receipt = json.loads((HERE/"sample/receipt.json").read_text())
        self.assertEqual(receipt["prompt_sha256"], hashlib.sha256((HERE/"TRY.md").read_bytes()).hexdigest())
        usage = receipt["usage"]
        self.assertEqual(usage["total_tokens"], usage["prompt_tokens"] + usage["completion_tokens"])
        for flags, name, status in [([], "strict", 1), (["--allow-fence"], "diagnostic", 0)]:
            run = subprocess.run([sys.executable, "-B", "check.py", *flags, "sample/answer.txt"],
                                 cwd=HERE, capture_output=True, text=True)
            self.assertEqual(run.returncode, status, run.stderr)
            self.assertEqual(run.stdout, (HERE/"sample"/(name + ".csv")).read_text())
