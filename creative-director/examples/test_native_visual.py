import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

FILE = Path(__file__).with_name("native_visual_smoke.py")
SPEC = importlib.util.spec_from_file_location("native_visual_smoke", FILE)
visual = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(visual)


class VisualSmokeTests(unittest.TestCase):
    def fixture(self, directory):
        font = directory / "fake.otf"
        # Header-only synthetic file; intentionally not a usable font.
        font.write_bytes(b"OTTO" + b"_" * 64)
        license_file = directory / "license.txt"
        license_file.write_text("Synthetic test evidence, not font licensing.")
        return font, license_file, directory / "output"

    def test_missing_font_and_existing_output_fail_before_runner(self):
        with tempfile.TemporaryDirectory() as scratch:
            font, license_file, out = self.fixture(Path(scratch))
            out.mkdir()
            with self.assertRaisesRegex(visual.Blocked, "new_output_directory_required"):
                visual.smoke(font, license_file, out, runner=lambda *args, **kwargs: self.fail())
            font.unlink()
            with self.assertRaisesRegex(visual.Blocked, "required_local_file_missing"):
                visual.smoke(font, license_file, out, runner=lambda *args, **kwargs: self.fail())

    def test_collection_font_rejected(self):
        with tempfile.TemporaryDirectory() as scratch:
            font, license_file, out = self.fixture(Path(scratch))
            font.write_bytes(b"ttcf" + b"_" * 64)
            with self.assertRaisesRegex(visual.Blocked, "standalone_otf_required"):
                visual.smoke(font, license_file, out, runner=lambda *args, **kwargs: self.fail())

    def test_missing_dependencies_produce_no_artifacts(self):
        with tempfile.TemporaryDirectory() as scratch:
            font, license_file, out = self.fixture(Path(scratch))
            calls = []
            def runner(font, out, command, **kwargs):
                calls.append(command)
                return json.dumps({name: name not in ("cv2", "skia", "uharfbuzz")
                                   for name in visual.MODULES}).encode()
            with self.assertRaisesRegex(visual.Blocked, "missing_runtime_dependencies: cv2, skia, uharfbuzz"):
                visual.smoke(font, license_file, out, runner=runner)
            self.assertEqual(len(calls), 1)
            self.assertFalse(out.exists())

    def test_output_read_ceiling_and_font_change(self):
        self.assertEqual(visual.read_output(io.BytesIO(b"1234"), 4), b"1234")
        with self.assertRaisesRegex(visual.Blocked, "isolated_output_budget_exceeded"):
            visual.read_output(io.BytesIO(b"12345"), 4)
        with tempfile.TemporaryDirectory() as scratch:
            font, license_file, out = self.fixture(Path(scratch))
            def runner(font, output, command, **kwargs):
                font.write_bytes(b"OTTO" + b"X" * 64)
                return json.dumps({name: True for name in visual.MODULES}).encode()
            with self.assertRaisesRegex(visual.Blocked, "font_or_license_changed"):
                visual.smoke(font, license_file, out, runner=runner)
            self.assertFalse(out.exists())

    def test_motion_rejects_static_and_truncated(self):
        frame = bytes(visual.WIDTH*visual.HEIGHT*3)
        with self.assertRaisesRegex(visual.Blocked, "no_motion_evidence"):
            visual.motion_proof(frame * visual.FRAMES)
        with self.assertRaisesRegex(visual.Blocked, "decoded_frame_count_mismatch"):
            visual.motion_proof(frame)
        moving = b"".join(bytes([i*2]) * len(frame) for i in range(visual.FRAMES))
        self.assertEqual(visual.motion_proof(moving)["distinctFrames"], visual.FRAMES)

    def test_probe_rejects_extra_stream_and_wrong_frame_count(self):
        stream = dict(codec_type="video",codec_name="h264",width=320,height=180,
                      avg_frame_rate="60/1",nb_read_frames="96")
        video = {"streams":[stream],"format":{"duration":"1.600"}}
        visual.probe_movie(json.dumps(video))
        with self.assertRaisesRegex(visual.Blocked, "unexpected_streams"):
            visual.probe_movie(json.dumps({**video,"streams":[stream,{"codec_type":"audio"}]}))
        with self.assertRaisesRegex(visual.Blocked, "unexpected_video_format"):
            visual.probe_movie(json.dumps({**video,"streams":[{**stream,"nb_read_frames":"95"}]}))


if __name__ == "__main__":
    unittest.main()
