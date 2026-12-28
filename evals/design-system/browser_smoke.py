"""End-to-end smoke test with Chrome, synthetic submissions and no model client."""
import csv
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

import bench
import judge
from page_checks import VIEWPORTS
from render_page import render


class BrowserSmoke(unittest.TestCase):
    def test_demo(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "demo"
            self.assertEqual(bench.main(["demo", "--out", str(out), "--suite", "D6"]), 0)
            with (out / "scores.csv").open(encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 60)
            self.assertEqual(len(list((out / "shots").glob("*.png"))), 120)
            for row in rows:
                with self.subTest(case=row["case"], arm=row["arm"]):
                    checks = json.loads(row["checks"])
                    self.assertEqual(row["points"], "10", [k for k, ok in checks.items() if not ok])
                    for column, expected in zip(("narrow", "wide"), VIEWPORTS[row["case"]]):
                        png = (out / row[column]).read_bytes()
                        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
                        self.assertEqual(struct.unpack(">II", png[16:24]), expected)
            print("60 synthetic submissions, 600 checks, 120 viewport PNGs")
            with (out / "visual.csv").open(encoding="utf-8", newline="") as file:
                header, *marks = csv.reader(file)
            self.assertEqual(len(marks), 60)
            with (out / "visual.csv").open("w", encoding="utf-8", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(header)
                for row in marks:
                    writer.writerow([*row[:3], "2", "1", "2", "2", "1", "合成评分，验证配对"])
            self.assertEqual(bench.main(["visual", str(out)]), 0)
            visual = json.loads((out / "visual-summary.json").read_bytes())
            self.assertEqual(visual["models"][bench.DEMO]["paired"], 20)
            self.assertEqual(visual["source_suite"], "D6")
            vote = dict(scores=[1, 2, 0, 1, 2], narrow="窄屏标题清晰", wide="宽屏层级可辨")
            with patch("vision_hosts.catalog", return_value=("demo", {"reviewer": "a" * 64})), \
                    patch("vision_hosts.request", return_value=(json.dumps(vote), {}, "ok")) as request:
                self.assertEqual(judge.main(["run", str(out), "--all", "--jobs", "3"]), 0)
                self.assertEqual(request.call_count, 60)
            ratings = json.loads((out / "judges/judge-summary.json").read_bytes())
            self.assertEqual(ratings["config"]["source_suite"], "D6")
            self.assertEqual(ratings["overall"]["paired"], 20)
            for report in (ratings, json.loads((out / "summary.json").read_bytes())):
                self.assertEqual(report["sets"]["original"]["paired"], 5)
                self.assertEqual(report["sets"]["new"]["paired"], 15)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel="chrome", chromium_sandbox=True)
                page = browser.new_page(offline=True)
                for filename in ("report.html", "blind.html", "visual-report.html", "judges/judge-report.html"):
                    page.goto((out / filename).as_uri())
                    page.evaluate("""() => {
                        for (const group of document.querySelectorAll('details')) group.open = true;
                        for (const img of document.images) img.loading = 'eager';
                    }""")
                    page.wait_for_function("""() => document.images.length === 120 &&
                        [...document.images].every(img => img.naturalWidth > 0)""", timeout=15000)
                    for width in (390, 1440):
                        page.set_viewport_size({"width": width, "height": 860})
                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                    print(filename, "all 120 images load, layout fits 390 and 1440 px")
                browser.close()

    def test_negative_controls(self):
        blank = render("chrome", "tasks", "<html><body>无可用控件</body></html>")
        self.assertEqual(sum(blank["checks"].values()), 0)
        external = render("chrome", "inbox", '<html><img src="https://external.invalid/a.png"></html>')
        self.assertIn("invalid", external)


if __name__ == "__main__":
    unittest.main(verbosity=2)
