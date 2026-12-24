import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1] / "skills/cinetic-native"
spec = importlib.util.spec_from_file_location("native_preflight", BASE / "scripts/preflight.py")
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class NativeTests(unittest.TestCase):
    def test_pinned_studio_complete(self):
        pin = json.loads(native.PIN.read_text())
        self.assertEqual(len(pin["studio"]), 25)
        self.assertEqual(len(pin["remotion"]), 372)
        root = BASE.parents[1] / "vendor/cinetic-studio"
        self.assertEqual({str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()},
                         {e["path"] for e in pin["studio"]})
        self.assertEqual(native.verify_sources(root, pin["studio"]), [])

    def test_unavailable_remotion_is_not_generic_fallback(self):
        result = native.assess("remotion")
        self.assertFalse(result["sourceVerified"])
        self.assertFalse(result["preflightPassed"])
        self.assertFalse(result["productionReady"])

    def test_modified_or_symlink_source_rejected(self):
        entry = {"path": "test.txt", "size": 3, "blob": native.blob_id(b"abc")}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            file = root / "test.txt"
            file.write_bytes(b"abc")
            self.assertEqual(native.verify_sources(root, [entry]), [])
            file.write_bytes(b"xyz")
            self.assertEqual(native.verify_sources(root, [entry]), ["test.txt"])
            file.write_bytes(b"abc")
            (root / "unknown.py").write_text("unexpected")
            self.assertEqual(native.verify_sources(root, [entry]), ["unknown.py"])
            (root / "unknown.py").unlink()
            file.rename(root / "other")
            file.symlink_to(root / "other")
            self.assertEqual(native.verify_sources(root, [entry]), ["other", "test.txt"])

    def test_runtime_failure_does_not_hide_source_success(self):
        def importer(name):
            if name == "cv2":
                raise ImportError("private details")
        result = native.assess("studio", importer=importer)
        self.assertTrue(result["sourceVerified"])
        self.assertFalse(result["preflightPassed"])
        self.assertFalse(result["nativeRenderVerified"])
        self.assertFalse(result["productionReady"])
        self.assertNotIn("private details", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
