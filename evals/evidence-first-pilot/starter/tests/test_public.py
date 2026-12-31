import pathlib
import subprocess
import sys
import tempfile
import unittest


class ExportTest(unittest.TestCase):
    def run_cli(self, text):
        with tempfile.TemporaryDirectory() as d:
            source = pathlib.Path(d) / 'input.csv'
            output = pathlib.Path(d) / 'output.json'
            source.write_text(text, encoding='utf-8')
            result = subprocess.run(
                [sys.executable, '-B', '-m', 'report_export', str(source), str(output)],
                capture_output=True, text=True, check=False,
            )
            return result, output.read_bytes() if output.exists() else None

    def test_valid(self):
        result, output = self.run_cli('name,cents\n Alice ,2\nBob,0\n')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(output, b'{"rows":[{"name":"Alice","cents":2},{"name":"Bob","cents":0}]}\n')

    def test_invalid_returns_error(self):
        result, _ = self.run_cli('name,cents\nAlice,bad\n')
        self.assertEqual(result.returncode, 1)


if __name__ == '__main__':
    unittest.main()
