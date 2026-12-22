"""Local checks for the synthetic five-photo edit. Uses no network or media."""
import json
import runpy
import unittest
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent


def tool(skill, file):
    return runpy.run_path(str(HERE.parent / "skills" / skill / "scripts" / file))


propose = tool("creative-director", "connections.py")["propose"]
editor = tool("storyboard", "check_cinema.py")
check = editor["check"]
probe = tool("visual-review", "probe_cut.py")


class CinemaTests(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((HERE / "inventory.json").read_text(encoding="utf-8"))
        self.plan = json.loads((HERE / "cinema.json").read_text(encoding="utf-8"))

    def test_across_batches(self):
        a, b = self.rows[1:3]
        between = [{"id": str(i), "color": "amber"} for i in range(40)]
        pairs = propose([a, *between, b])
        self.assertEqual(len(pairs), 1)
        self.assertEqual(pairs[0]["ids"], ["P02", "P03"])
        self.assertEqual(pairs[0]["effect"], "match")

    def test_sequence(self):
        a, b = self.rows[2:4]
        self.assertEqual(propose([a, b])[0]["effect"], "sequence")
        b["protected"] = True
        self.assertEqual(propose([a, b]), [])

    def test_unreliable_inputs(self):
        self.assertEqual(propose([{"id": "01"}, {"id": "02"}]), [])
        for row in ({"id": "P01"}, {"id": "P06", "anchor": [True, 1]}):
            with self.assertRaises(ValueError):
                propose(self.rows + [row])

    def test_timeline(self):
        report = check(self.plan)
        self.assertEqual((report["shots"], report["frames"], report["seconds"]), (3, 780, 13))
        self.assertEqual(report["primary"], 4)
        self.assertEqual(report["wallOnly"], ["P05"])
        self.assertEqual(report["captionHolds"], [{"shot": 1, "intervalMinusFadesMs": 2200}])
        self.assertEqual([e["frame"] for e in report["plannedFoley"]], [120, 330, 420])

    def test_muted_foley_stays_editable(self):
        self.plan["sound"]["ambience"] = False
        self.assertEqual(check(self.plan)["plannedFoley"], [])
        self.assertEqual(self.plan["shots"][1]["sfx"], "bell")

    def test_coverage(self):
        self.plan["cinema"]["coverage"] = "all"
        with self.assertRaisesRegex(ValueError, "missing primary"):
            check(self.plan)
        self.plan["cinema"]["coverage"] = "highlights"
        self.plan["shots"][-1]["effect"] = "photo"
        with self.assertRaisesRegex(ValueError, "missing primary"):
            check(self.plan)
        self.plan["assets"].pop()
        self.plan["cinema"]["coverage"] = "all"
        self.assertEqual(check(self.plan)["primary"], 4)

    def test_invalid_repeats(self):
        self.plan["shots"][-1]["layers"][0]["assetId"] = "P02"
        with self.assertRaisesRegex(ValueError, "repeated"):
            check(self.plan)

    def precision_plan(self):
        self.plan["cinema"].update(precision=True, count=4)
        self.plan["shots"][-1].update(
            effect="photo",
            craft={"focus": [0.48, 0.5], "motif": "ring", "move": "pull", "color": "#a8CCff", "link": 1},
        )
        return self.plan

    def test_exact_selection_and_return(self):
        plan = self.precision_plan()
        result = check(plan, select=4)
        self.assertEqual(result["primaryIds"], ["P02", "P03", "P04", "P01"])
        self.assertEqual(result["omitted"], ["P05"])
        self.assertEqual(result["wallOnly"], [])
        self.assertEqual(result["callbacks"], [
            {"fromShot": 1, "toShot": 3, "motif": "ring", "fromFrame": 0, "toFrame": 420},
        ])
        del plan["cinema"]["count"]
        self.assertEqual(check(plan)["primary"], 4)
        with self.assertRaisesRegex(ValueError, "requested photo count"):
            check(plan, select=3)
        plan["cinema"]["coverage"] = "all"
        with self.assertRaisesRegex(ValueError, "missing primary"):
            check(plan)
        plan["assets"].pop()
        self.assertEqual(check(plan)["omitted"], [])

    def test_strict_selection_rejects_wall(self):
        with self.assertRaisesRegex(ValueError, "wall"):
            check(self.plan, select=4)
        self.plan["cinema"]["precision"] = True
        with self.assertRaisesRegex(ValueError, "wall"):
            check(self.plan)

    def test_global_ids_across_a_large_selection(self):
        plan = self.precision_plan()
        plan["assets"] = [{"id": f"P{i:02d}"} for i in range(1, 182)]
        plan["cinema"]["count"] = 30
        plan["timeline"]["totalFrames"] = 2700
        plan["music"] = {"tempoBpm": 120, "cueFrames": [0]}
        last = plan["shots"][-1]
        plan["shots"] = []
        for index in range(30):
            shot = deepcopy(last)
            start = index * 90
            shot.update(shot=index + 1, startFrame=start, endFrame=start + 90)
            shot["layers"][0]["assetId"] = f"P{7 + index * 6:02d}"
            if index:
                shot["transitionIn"].update(startFrame=start, endFrame=start)
            else:
                del shot["transitionIn"]
            if index < 29:
                del shot["craft"]["link"]
            plan["shots"].append(shot)
        result = check(plan, select=30)
        self.assertEqual(result["primaryIds"][-1], "P181")
        self.assertEqual(len(result["omitted"]), 151)
        self.assertEqual(result["wallOnly"], [])
        self.assertEqual(result["callbacks"][0]["toShot"], 30)

    def test_protected_frame(self):
        layer = self.plan["shots"][0]["layers"][0]
        for target, key, invalid in (
            (layer["from"], "cx", -0.01), (layer["to"], "cy", True),
            (layer["to"], "zoom", 2.1), (layer, "fit", "stretch"),
        ):
            old, target[key] = target[key], invalid
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "shot 1"):
                check(self.plan)
            target[key] = old

    def test_selection_contract(self):
        plan = self.precision_plan()
        for count in (False, None, 0, 3, 4.0, 5, 6):
            plan["cinema"]["count"] = count
            with self.subTest(count=count), self.assertRaisesRegex(ValueError, "selection count"):
                check(plan)
        plan["cinema"]["count"] = 4
        for settings in ({"precision": False}, {"precision": 1}, {}, {"precision": True, "coverage": "all"}):
            plan["cinema"] = {"version": 2, "aspect": "auto", "coverage": "highlights", "count": 4, **settings}
            with self.subTest(settings=settings), self.assertRaisesRegex(ValueError, "precision"):
                check(plan)

    def test_craft_bounds_and_no_repeated_sources(self):
        plan = self.precision_plan()
        closing = plan["shots"][-1]
        for key, invalid in (
            ("focus", [0.2]), ("focus", [1.01, 0]), ("focus", [0, True]), ("focus", [float("nan"), 1]),
            ("link", 0), ("link", 3), ("link", 2.5), ("link", True), ("color", "#ffaa22\n"),
            ("motif", "custom"), ("move", "spin"),
        ):
            old, closing["craft"][key] = closing["craft"][key], invalid
            with self.subTest(key=key, invalid=invalid), self.assertRaisesRegex(ValueError, "shot 3"):
                check(plan)
            closing["craft"][key] = old
        closing["layers"][0]["assetId"] = "P02"
        with self.assertRaisesRegex(ValueError, "repeated"):
            check(plan)
        closing["layers"][0]["assetId"] = "P01"
        del plan["cinema"]["precision"], plan["cinema"]["count"]
        with self.assertRaisesRegex(ValueError, "craft requires precision"):
            check(plan)

    def test_sequence_shutter_contacts(self):
        plan = self.precision_plan()
        middle = plan["shots"][1]
        middle.update(effect="sequence", sfx="shutter")
        self.assertEqual([s["frame"] for s in check(plan)["plannedFoley"]], [120, 330, 420])
        middle["layers"].append(dict(middle["layers"][0], assetId="P05"))
        for index, layer in enumerate(middle["layers"]):
            layer["boxPx"] = [index * 640, 0, 640, 1080]
        plan["cinema"]["count"] = 5
        self.assertEqual([s["frame"] for s in check(plan)["plannedFoley"]], [120, 300, 360, 420])
        plan["sound"]["ambience"] = False
        self.assertEqual(check(plan)["plannedFoley"], [])

    def test_portrait(self):
        self.plan["cinema"]["aspect"] = "portrait"
        with self.assertRaisesRegex(ValueError, "aspect"):
            check(self.plan)
        self.plan["timeline"].update(width=1080, height=1920)
        for shot in self.plan["shots"]:
            for layer in shot["layers"]:
                x, y, w, h = layer["boxPx"]
                layer["boxPx"] = [y, x, h, w]
        self.assertEqual(check(self.plan)["shots"], 3)

    def test_effect_layer_counts(self):
        lead, middle, _ = self.plan["shots"]
        for effect in ("panels", "sequence"):
            lead["effect"] = effect
            with self.subTest(effect=effect), self.assertRaisesRegex(ValueError, "two or three"):
                check(self.plan)
        lead["effect"] = "orbit"
        for effect in ("photo", "title", "match", "window", "wall"):
            middle["effect"] = effect
            with self.subTest(effect=effect), self.assertRaisesRegex(ValueError, "one primary"):
                check(self.plan)
        middle["effect"] = "orbit"
        self.assertEqual(check(self.plan)["effects"]["orbit"], 2)
        lead["effect"] = "wall"
        with self.assertRaisesRegex(ValueError, "close the film"):
            check(self.plan)

    def test_uninterrupted_effects(self):
        effects = ["panels"] * 3 + ["orbit"] * 4 + ["photo"] * 4 + ["panels"] * 5
        shots = [{"shot": i + 1, "effect": effect, "startFrame": i * 60, "endFrame": (i + 1) * 60}
                 for i, effect in enumerate(effects)]
        prompts = editor["playback_prompts"](shots, 20)
        self.assertEqual([(p["firstShot"], p["lastShot"], p["startMs"], p["endMs"]) for p in prompts],
                         [(4, 7, 3000, 7000), (12, 16, 11000, 16000)])

    def test_caption_clear_window(self):
        lead, middle, closing = self.plan["shots"]
        self.assertEqual(check(self.plan)["playbackPrompts"], [])
        lead["caption"]["lines"] = ["日" * 10]
        middle["caption"] = dict(lead["caption"], lines=["日" * 20], startFrame=240, endFrame=420,
                                  fadeInMs=100, fadeOutMs=300)
        closing["transitionIn"].update(kind="iris", startFrame=408, endFrame=432)
        prompts = check(self.plan)["playbackPrompts"]
        # The title is open for 38%. On shot 2, incoming iris and outgoing fade dominate.
        self.assertEqual([(p["firstShot"], p["clearMs"], p["targetMs"]) for p in prompts],
                         [(1, 1520, 1600), (2, 2500, 3000)])
        middle["caption"]["fadeOutMs"] = 100
        self.assertEqual(check(self.plan)["playbackPrompts"][1]["clearMs"], 2600)
        del middle["caption"]
        lead["effect"] = "photo"
        lead["caption"].update(lines=["字"], startFrame=0, endFrame=60, fadeInMs=100, fadeOutMs=100)
        self.assertEqual(check(self.plan)["playbackPrompts"], [])
        lead["caption"]["fadeInMs"] = 101
        self.assertEqual(check(self.plan)["playbackPrompts"][0]["clearMs"], 799)

    def test_overview_duration_and_count(self):
        self.plan["assets"] = [{"id": f"P{i:02d}"} for i in range(1, 20)]
        closing = self.plan["shots"][-1]
        self.plan["timeline"]["totalFrames"] = closing["endFrame"] = 720
        self.assertEqual(check(self.plan)["playbackPrompts"], [])
        self.plan["assets"].append({"id": "P20"})
        prompt, = check(self.plan)["playbackPrompts"]
        self.assertEqual((prompt["firstShot"], prompt["clearMs"], prompt["targetMs"]), (3, 650, 750))
        self.plan["timeline"]["totalFrames"] = closing["endFrame"] = 780
        self.assertEqual(check(self.plan)["playbackPrompts"], [])

    def test_timing_damage(self):
        shot = self.plan["shots"][1]
        for item, key, invalid in (
            (shot, "startFrame", 241),
            (shot["transitionIn"], "endFrame", 270),
            (shot, "sfx", "unsupported"),
            (self.plan["music"], "tempoBpm", 0),
            (self.plan, "requestedDurationMs", 12000),
            (self.plan["shots"][0]["caption"], "fadeInMs", 2600),
            (self.plan["music"], "cueFrames", [0, 200, 420]),
        ):
            old, item[key] = item[key], invalid
            with self.subTest(key=key), self.assertRaises(ValueError):
                check(self.plan)
            item[key] = old

    def test_export_evidence(self):
        video = {"codec_type": "video", "width": 1920, "height": 1080, "avg_frame_rate": "60/1",
                 "duration": "13", "nb_read_frames": "780", "start_time": "0"}
        audio = {"codec_type": "audio", "start_time": "0", "duration": "13"}
        report = probe["technical"](self.plan, [video, audio])
        self.assertTrue(all(report["checks"].values()))
        self.assertIn("audio_sync", report["unchecked"])
        audio["start_time"] = "0.2"
        self.assertFalse(probe["technical"](self.plan, [video, audio])["checks"]["audioStart"])
        self.assertFalse(probe["technical"](self.plan, [video])["checks"]["audioTracks"])
        self.plan["sound"].update(music="none", ambience=False)
        self.assertTrue(probe["technical"](self.plan, [video])["checks"]["audioTracks"])

    def test_pace(self):
        self.assertEqual(probe["windows"]([0.5] * 18), {})
        windows = probe["windows"]([0] * 19 + [1] * 19)
        self.assertEqual(windows["quiet"]["from"], 0)
        self.assertEqual(windows["busy"]["from"], 1.9)


if __name__ == "__main__":
    unittest.main()
