"""Contracts for the newer local backends: package inspection, GLSL lens, semantic
matting, RIFE interpolation and Alight effect conversion. Heavy optional assets
skip instead of failing so the suite stays runnable offline."""
import json
import tempfile
import unittest
from pathlib import Path

import cv2 as cv
import numpy as np

from common import ROOT, read

PACKS = ROOT / "downloads/staging/editors/inventory.json"
CAR = ROOT / "library/vice/66.mp4"
ROAD = ROOT / "library/vice/52427.mp4"
UVG = ROOT / "downloads/staging/UVG/truth.mkv"


def semantic_available():
    try:
        import semantic
        return semantic.available()
    except Exception:
        return False


def frame(path, index):
    cap = cv.VideoCapture(str(path))
    cap.set(cv.CAP_PROP_POS_FRAMES, index)
    ok, im = cap.read()
    cap.release()
    if not ok:
        raise unittest.SkipTest(f"unreadable fixture {path.name}")
    return im


class PackInspection(unittest.TestCase):
    def test_inventory_and_adapters(self):
        if not PACKS.is_file():
            raise unittest.SkipTest("no downloaded pack inventory")
        import packs
        items = read(PACKS)["items"]
        adapted = [r for r in items if r["status"] == "adapted"]
        self.assertEqual({r["id"] for r in adapted}, set(packs.REVIEWED.values()))
        for row in adapted:
            doc = packs.adapt((PACKS.parent / row["staged"]).read_bytes())
            self.assertEqual(doc["id"], row["id"])
            self.assertTrue(doc["loss"])
            self.assertTrue(doc["parameters"])
        # The reviewed files are original editor presets, not our own samples.
        self.assertTrue(all((PACKS.parent / r["staged"]).read_bytes()[:4] == b"RIFX" for r in adapted))

    def test_archive_member_safety(self):
        import packs
        for bad in ["../escape.ffx", "a/../b.ffx", "C:/x.ffx", "con.ffx", "x\0.ffx",
                    "folder/CON.ffx", "a<b.ffx", "name ", "folder./x.ffx"]:
            with self.assertRaises(ValueError):
                packs.safe(bad)
        self.assertEqual(packs.safe("Solo.aep presets/Zoom.Out.ffx"),
                         "solo.aep presets/zoom.out.ffx")
        with self.assertRaises(ValueError):
            packs.rifx(b"NOTR" + b"\0" * 40)

    def test_rifx_keyframes(self):
        import packs
        if not PACKS.is_file():
            raise unittest.SkipTest("no downloaded pack inventory")
        row = next(r for r in read(PACKS)["items"] if r.get("id") == "lc_velocity")
        doc = packs.rifx((PACKS.parent / row["staged"]).read_bytes())
        keys = [p for p in doc["properties"] if p["match"] == "ADBE Timewarp-0003"][0]["keys"]
        self.assertEqual([round(k["value"][0]) for k in keys], [30, 100, 20])
        self.assertTrue(all(k["in_speed"] and k["out_influence"] for k in keys))


class LensShader(unittest.TestCase):
    def test_grade_matches_cpu_pipeline(self):
        import lens, color
        try:
            lens.context()
        except Exception:
            raise unittest.SkipTest("no GL context on this machine")
        im = frame(CAR, 288) if CAR.is_file() else np.random.default_rng(1).integers(0, 255, (96, 64, 3), np.uint8)
        spec = dict(gamma=1.15, saturation=1.1, vibrance=.25, highlight_recovery=.5,
                    shadow_tint=[.03, .006, .024])
        cpu = color.apply_uint8(im, spec)
        gpu = lens.apply(im, grade=spec)
        self.assertEqual(cpu.shape, gpu.shape)
        self.assertLess(float(np.abs(cpu.astype(int) - gpu.astype(int)).mean()), 1.2)
        self.assertFalse(lens.metrics["fallbacks"])
        self.assertEqual(lens.metrics["frames"].get("grade"), 1)

    def test_transition_and_overlay_shapes(self):
        import lens
        a = np.full((64, 48, 3), 40, np.uint8)
        b = np.full((64, 48, 3), 200, np.uint8)
        mid = lens.apply(a, b, .5, direction=-1)
        self.assertEqual(mid.shape, a.shape)
        self.assertGreater(float(mid.mean()), float(a.mean()))
        self.assertLess(float(mid.mean()), float(b.mean()))
        out = lens.apply(a, amount=.6, alpha=.8, clock=.3)
        self.assertEqual(out.shape, a.shape)


@unittest.skipUnless(semantic_available(), "semantic backend unavailable")
class SemanticMatteTest(unittest.TestCase):
    def test_car_mask_is_selective(self):
        import semantic
        ids = semantic.class_ids(["car"])
        car = frame(CAR, 288)
        road = frame(ROAD, 120)
        self.assertGreater(float(semantic.raw_mask(car, ids).mean()), .05)
        self.assertLess(float(semantic.raw_mask(road, ids).mean()), .01)
        self.assertEqual(semantic.labels(ids), ["car"])
        with self.assertRaises(ValueError):
            semantic.class_ids(["hovercraft"])

    def test_temporal_smoothing_and_stats(self):
        import semantic
        state = semantic.SemanticMatte(["car"], .02, .95, .72)
        car = frame(CAR, 288)
        masks = [state.update(car) for _ in range(3)]
        self.assertTrue(all(m.shape == car.shape[:2] for m in masks))
        stats = state.stats()
        self.assertEqual(stats["semantic_updates"], 3)
        self.assertFalse(stats["semantic_is_depth_estimation"])
        self.assertGreaterEqual(stats["semantic_min_confidence"], .5)


@unittest.skipUnless(__import__("rife").available(), "tools/rife missing")
class RifeBackendTest(unittest.TestCase):
    def test_pair_interpolation(self):
        import rife
        a = frame(CAR, 280)
        b = frame(CAR, 292)
        with tempfile.TemporaryDirectory(dir=ROOT / "cache") as work:
            (Path(work) / "in").mkdir()
            cv.imwrite(str(Path(work) / "in" / "00000000.png"), a)
            cv.imwrite(str(Path(work) / "in" / "00000001.png"), b)
            report = rife.run(Path(work) / "in", Path(work) / "out", 3)
            self.assertEqual(report["frames"], 3)
            mid = cv.imread(str(sorted((Path(work) / "out").rglob("*.png"))[1]))
            # An invented intermediate must differ from both real neighbours.
            self.assertGreater(float(np.abs(mid.astype(int) - a.astype(int)).mean()), .5)
            self.assertGreater(float(np.abs(mid.astype(int) - b.astype(int)).mean()), .5)

    def test_rebuild_beats_hold_and_blend(self):
        if not UVG.is_file():
            raise unittest.SkipTest("no 120 fps truth fixture")
        import rife
        with tempfile.TemporaryDirectory(dir=ROOT / "cache") as work:
            scores = rife.benchmark(UVG, list(range(0, 28)), 4, work)
        self.assertEqual(scores["source_fps"], 30)
        self.assertGreater(scores["rife"]["mean_psnr"], scores["hold"]["mean_psnr"])
        self.assertGreater(scores["rife"]["mean_psnr"], scores["blend"]["mean_psnr"])


class AlightEffects(unittest.TestCase):
    def test_text_effect_conversion(self):
        import alight
        xml = ("""<?xml version='1.0' encoding='UTF-8' ?>
<scene title="fx" width="720" height="1280" totalTime="2000" fps="30">
  <text id="1" startTime="0" endTime="2000">
    <content>TEST</content>
    <effect id="com.alightcreative.effects.shake2">
      <property name="mag" type="float">
        <kf t="0" v="0"/><kf t="1" v="60"/>
      </property>
      <property name="freq" type="float" value="6"/>
      <property name="angle" type="float" value="45"/>
    </effect>
    <effect id="com.alightcreative.effects.lightglow">
      <property name="radius" type="float" value="30"/>
      <property name="intensity" type="float" value="1.2"/>
    </effect>
    <effect id="com.alightcreative.effects.rgbsep">
      <property name="strength" type="float" value="5"/>
    </effect>
  </text>
</scene>""").encode()
        plan = {"fps": 30, "frames": 60}
        report = alight.parse(xml, plan)
        title = plan["titles"][0]
        self.assertGreater(len(title["curves"]["x"]), 30)
        self.assertGreater(max(abs(v) for _, v, *_ in title["curves"]["x"]), 0)
        self.assertEqual(title["neon"]["radius"], 30)
        self.assertEqual(title["chromatic"]["offset"], 5)
        self.assertEqual(len(report["converted"]), 3)

    def test_real_fixture_inventories_effects(self):
        fixture = ROOT / "downloads/staging/alight/Comett1225-effects-fixture.xml"
        if not fixture.is_file():
            raise unittest.SkipTest("no AbsentMotion fixture")
        import alight
        plan = {"fps": 30, "frames": 61}
        report = alight.parse(fixture.read_bytes(), plan)
        self.assertEqual(len(report["layers"]), 281)
        self.assertGreaterEqual(len(report["effect_parameters"]), 200)
        self.assertFalse(plan.get("titles"))
        shake = [p for p in report["effect_parameters"] if "suggested_clip_camera" in p]
        self.assertTrue(shake)
        self.assertLessEqual(shake[0]["suggested_clip_camera"]["shake"]["amount"], .12)

    def test_comments_allowed_declarations_still_refused(self):
        import alight
        ok = b'<?xml version="1.0"?><!-- harmless --><scene width="10" height="10"><text id="1" startTime="0" endTime="100"><content>A</content></text></scene>'
        alight.parse(ok, {"fps": 30, "frames": 10})
        for bad in [b'<!DOCTYPE scene [<!ENTITY x "y">]><scene/>',
                    b'<?php echo 1 ?><scene/>']:
            with self.assertRaises(ValueError):
                alight.parse(bad, {"fps": 30, "frames": 10})


class ResourceRegistry(unittest.TestCase):
    def test_production_verified_requires_render_manifest(self):
        import registry
        doc = registry.load()
        pack = next(g for g in doc["groups"] if g["id"] == "pack-all-in-one")
        astra = next(g for g in doc["groups"] if g["id"] == "astra-edits-kit")
        evidence = registry.render_evidence(pack)
        self.assertTrue(evidence, "adapted pack items were rendered in real jobs")
        for row in evidence:
            self.assertTrue(row["output_sha256"] and row["edit_manifest"])
            self.assertTrue(row["keys"])
        corpus = registry.project_references()
        pack_stages = registry.group_status(pack, corpus, evidence)
        self.assertIn("production-verified", pack_stages)
        self.assertIn("used-in-plan", pack_stages)
        # A group with plan mentions but zero render manifests stays weaker.
        astra_stages = registry.group_status(dict(astra, usage_keys=["__never__"]), corpus, [])
        self.assertNotIn("production-verified", astra_stages)

    def test_verify_drift_keeps_the_recorded_baseline(self):
        import registry, tempfile, shutil
        doc = registry.load()
        group = next(g for g in doc["groups"] if g["id"] == "alight-fixtures")
        before = group.get("manifest")
        if not (ROOT / "downloads/staging/alight").exists():
            self.skipTest("fixture source not present (clean machine)")
        registry.verify("alight-fixtures")  # establish baseline even on clean machines
        target = ROOT / group["path"] / "drift-probe.tmp"
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"probe")
            result = registry.verify("alight-fixtures")
            self.assertEqual(result["result"], "drifted")
            after = registry.load()["groups"]
            kept = next(g for g in after if g["id"] == "alight-fixtures")
            self.assertEqual(kept["manifest"], before, "drift must not rewrite the baseline")
            self.assertTrue(kept.get("drift_log") and kept["drift_log"][-1]["accepted"] is False)
        finally:
            target.unlink(missing_ok=True)
            settle = registry.verify("alight-fixtures", accept=True)
            self.assertIn(settle["result"], ("unchanged", "drift-accepted"))

    def test_ingest_refuses_unsafe_ids(self):
        import registry
        for bad in ("../evil", "UPPER", "a/b", ""):
            with self.assertRaises(ValueError):
                registry.ingest("downloads/staging/alight", group_id=bad, analyze=False)

    def test_evidence_ids_are_bounded(self):
        import registry
        rows = registry.status()
        self.assertGreaterEqual(len(rows), 10)
        for row in rows:
            self.assertLessEqual(row["renders"], 40)
            self.assertTrue(row["stages"])


class InsightLayer(unittest.TestCase):
    def test_build_and_query_with_provenance(self):
        import insight, fixtures, tempfile
        src = fixtures.lab_clip()
        (ROOT / "cache").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "cache") as work:
            index = insight.build(src.relative_to(ROOT).as_posix(), Path(work))
            self.assertTrue(index["counts"].get("visual", 0) > 4)
            rows = insight.query(Path(work), at=1.0, window=0.6)
            self.assertTrue(rows["rows"])
            for row in rows["rows"]:
                self.assertIn("method", row["provenance"])
                self.assertIn("confidence", row["provenance"])
            # measured rows must never claim model confidence
            for row in rows["rows"]:
                if row["provenance"]["method"] in ("downsampled-frame-stats", "pcm-rms", "ffprobe"):
                    self.assertGreaterEqual(row["provenance"]["confidence"], 0.9)
                if row["kind"] == "cut_candidate":  # derived heuristic confidence
                    self.assertTrue(0.3 <= row["provenance"]["confidence"] <= 0.92)
            limited = insight.query(Path(work), kind="visual")
            self.assertTrue(all(r["kind"] == "visual" for r in limited["rows"]))


    def test_ocr_text_events_when_available(self):
        import insight, fixtures, importlib.util, tempfile
        if importlib.util.find_spec("rapidocr_onnxruntime") is None:
            self.skipTest("rapidocr not installed")
        (ROOT / "cache").mkdir(exist_ok=True)
        src = fixtures.lab_clip().relative_to(ROOT).as_posix()
        with tempfile.TemporaryDirectory(dir=ROOT / "cache") as work:
            index = insight.build(src, Path(work))
            rows = insight.query(Path(work), kind="text")["rows"]
            for row in rows:
                self.assertTrue(row["value"]["text"].strip())
                self.assertTrue(0.3 <= row["provenance"]["confidence"] <= 1.0)
                self.assertEqual(row["provenance"]["model"], "rapidocr-onnxruntime-1.4.4")
            self.assertEqual(index["counts"].get("text", 0), len(rows))


class PremiereWrapperContract(unittest.TestCase):
    """Static safety contract for the connection wrapper - NOT a live test.

    A live host test requires a verified Adobe installation and user approval;
    what we can enforce here is that the wrapper refuses to connect without a
    decrypted token and checks its authority profile first.
    """
    def test_wrapper_refuses_without_token_and_checks_authority(self):
        script = (ROOT / "scripts/premiere.mjs").read_text("utf8")
        self.assertIn("UXP token unavailable", script)
        self.assertIn("PREMIERE_MCP_CAPABILITIES", script)
        self.assertIn("inspect,edit,export,filesystem", script)
        self.assertIn("import.meta.url", script)  # root-relative, portable


class TimelineIR(unittest.TestCase):
    def test_rational_time_is_exact(self):
        import timeline
        fps = "30000/1001"
        # 29.97 fps: the 1001st boundary must land exactly, no float drift
        self.assertEqual(timeline.frame_at(timeline.time_of(1001, fps), fps), 1001)
        self.assertEqual(timeline.frame_at(1.001, fps), 30)
        for frame in (0, 1, 29, 30, 1001, 123457):
            self.assertEqual(timeline.frame_at(timeline.time_of(frame, fps), fps), frame)

    def test_migrate_flatten_roundtrip_on_real_plans(self):
        import timeline, json
        for rel in ("projects/VICE/proposal_005.json", "projects/ROSES/proposal_004.json",
                    "projects/ORBIT/proposal_004.json"):
            plan = json.loads((ROOT / rel).read_text("utf-8-sig"))
            ir = timeline.migrate(plan)
            back, warnings = timeline.flatten(ir)
            self.assertEqual(len(back["clips"]), len(plan["clips"]))
            self.assertEqual(back["frames"], plan["frames"])
            self.assertEqual(len(back["titles"]), len(plan.get("titles", [])))
            self.assertFalse([w for w in warnings if "extra video track" in w])

    def test_ops_undo_and_diff(self):
        import timeline, json
        plan = json.loads((ROOT / "projects/ROSES/proposal_004.json").read_text("utf-8-sig"))
        ir = timeline.migrate(plan)
        edited, record = timeline.apply(ir, {"op": "trim", "track": "V1",
                                             "clip": ir["tracks"][0]["clips"][0]["id"],
                                             "frames": 40})
        self.assertEqual(edited["tracks"][0]["clips"][0]["frames"], 40)
        change = timeline.diff(ir, edited)
        self.assertTrue(change["tracks"] and change["tracks"][0]["changed"])
        restored, _ = timeline.undo(edited)
        self.assertEqual(restored["tracks"][0]["clips"][0]["frames"],
                         ir["tracks"][0]["clips"][0]["frames"])
        self.assertFalse(restored["ops"])

    def test_nested_cycle_and_depth_guard(self):
        import timeline, json
        ir = timeline.migrate(json.loads((ROOT / "projects/ROSES/proposal_004.json").read_text("utf-8-sig")))
        # the same sequence included twice is a duplicated timeline = cycle
        ir["nested"] = [{"id": "a", "ref": "projects/ROSES/proposal_004.json", "offset": 0},
                        {"id": "b", "ref": "projects/ROSES/proposal_004.json", "offset": 1}]
        with self.assertRaises(ValueError):
            timeline.expand_nested(ir)
        ir["nested"] = [{"id": "x", "ref": "../../etc/passwd", "offset": 0}]
        with self.assertRaises(ValueError):
            timeline.expand_nested(ir)


if __name__ == "__main__":
    unittest.main()
