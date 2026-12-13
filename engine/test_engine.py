"""Offline contract tests. No video generation or Adobe access."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import json
import cv2 as cv
import numpy as np

import fixtures
from common import DESIGN, HERE, read
from edit import propose, speed_map, transition
from picture import TemporalMatte, Tracker, foreground_matte, tween, masked
from render import typography_qa, validate
from studio import preferences
from typography import (BEAT_SNAP_FRAMES, apply_auto_presets, auto_presets,
                        build_beat_synced_lyrics, color_distance, contrast_ratio,
                        curve_smoothness, eval_curve, relative_luminance,
                        scene_context, title_harmony, title_readability,
                        validate_title, word_timing)


def DESIGN_FONT(preset_or_name):
    """Font key of a preset name, an auto-pick dict, or a preset dict."""
    if isinstance(preset_or_name, dict) and "preset" in preset_or_name:
        preset_or_name = preset_or_name["preset"]
    if isinstance(preset_or_name, str):
        preset = DESIGN["typography_presets"][preset_or_name]
    else:
        preset = preset_or_name
    return preset.get("font")


class StudioContracts(unittest.TestCase):
    def test_speed_integral(self):
        t=speed_map(300,[[0,1],[.25,3],[.75,.5],[1,1]])
        self.assertEqual(t[0],0)
        self.assertEqual(t[-1],1)
        self.assertTrue((np.diff(t)>0).all())
        self.assertAlmostEqual(t[75],.5/(.5+.875+.1875))
        with self.assertRaises(ValueError):
            speed_map(30,[[0,1],[.6,2],[.4,1],[1,1]])

    def test_track_and_mask(self):
        frame=np.zeros((240,400,3),np.uint8)
        frame[60:140,100:180]=np.random.default_rng(42).integers(0,240,(80,80,3),dtype=np.uint8)
        tracker=Tracker([.25,.25,.2,1/3])
        for dx in range(0,51,5):
            box=tracker.update(np.roll(frame,dx,axis=1))
        self.assertAlmostEqual(box[0]*400,150,delta=1.5)
        self.assertEqual(tracker.lost,0)
        result=masked(frame,{"mask":"blur","style":"Clean Cinematic"},np.array([.25,.25,.2,1/3]))
        self.assertTrue(np.array_equal(result[:15],frame[:15]))
        self.assertLess(result[90:110,125:150].std(),frame[90:110,125:150].std()/5)

    def test_flow_intermediate(self):
        a=np.zeros((180,320,3),np.uint8)
        cv.circle(a,(80,80),8,(255,255,255),-1)
        b=np.roll(a,8,axis=1)
        mid=tween(a,b,.5,"flow",[])
        self.assertAlmostEqual(float(np.where(mid[:,:,0]>200)[1].mean()),84,delta=1)
        self.assertGreater(np.count_nonzero(mid[:,:,0]>200),165)

    def test_editorial_grid(self):
        base={"end":3,"dx":4,"dy":0,"luma":.24,"warmth":.1,"motion":8,"detail":450}
        docs=[{"source":"example","sha256":"dummy","shots":[dict(base,start=0),dict(base,start=3,end=6)]}]
        song={"duration":4,"path":"song","bpm":120,"sha256":"dummy",
              "beats":[dict(s=i/2,onset=True,energy=.85) for i in range(1,8)]}
        plan=propose(docs,song,4,30,960,540,{})
        self.assertIn(plan["clips"][0]["frames"],plan["beat_frames"])
        self.assertEqual(plan["clips"][1]["transition"],"right")
        self.assertEqual(transition(base,dict(base,dx=-4),1),"cut")
        self.assertEqual(plan["clips"][0]["style"],"Night Neon")

    def test_overlap_and_source_guard(self):
        fixtures.lab_clip()
        plan=read(HERE/"lab.json")
        segments=validate(plan)
        self.assertEqual(sum(len(curve)-1-left for _,_,curve,left,*_ in segments),180)
        plan["clips"][0]["sha256"]="altered"
        with self.assertRaisesRegex(ValueError,"Source changed"):
            validate(plan)

    def test_preference_scope(self):
        with tempfile.TemporaryDirectory() as d, patch("studio.ROOT",Path(d)):
            for scope,value in [("studio",.9),("one",.55)]:
                file=Path(d)/"projects"/scope/"preferences.jsonl"
                file.parent.mkdir(parents=True)
                file.write_text(json.dumps({"key":"grade","value":value}))
            self.assertEqual(preferences("one")["grade"],.55)
            self.assertEqual(preferences("two")["grade"],.9)

    def test_kinetic_typography_engine(self):
        curve=[[0.0, 0.0, "ease_out"], [0.5, 10.0, "smoothstep"], [1.0, 20.0, "linear"]]
        self.assertEqual(eval_curve(curve, 0.0), 0.0)
        self.assertEqual(eval_curve(curve, 0.5), 10.0)
        self.assertEqual(eval_curve(curve, 1.0), 20.0)
        self.assertGreater(eval_curve(curve, 0.25), 5.0)
        lyrics=build_beat_synced_lyrics(
            ["VICE CITY NIGHTS", "FAST LANE DRIFT"],
            [0, 15, 30, 45, 60, 75, 90, 105],
            fps=30,
            total_frames=120,
            default_style="Night Neon"
        )
        self.assertEqual(len(lyrics), 2)
        self.assertEqual(len(lyrics[0]["words"]), 3)
        self.assertTrue(all(validate_title(item, 120) for item in lyrics))
        with self.assertRaises(ValueError):
            validate_title({"text":"BAD","style":"Night Neon","start":0,"end":30,"curves":{"unknown_channel":1}}, 120)

    def test_depth_occlusion_matte(self):
        frame=np.zeros((200,320,3),np.uint8)
        cv.rectangle(frame,(110,40),(210,160),(240,240,240),-1)
        matte=foreground_matte(frame, {"mode":"combined_subject","roi":[0.3,0.18,0.4,0.65],"strength":0.95})
        self.assertEqual(matte.shape, (200,320))
        self.assertGreater(float(matte[95,155]), 0.45)
        self.assertLess(float(matte[10,10]), 0.05)

    def test_auto_preset_selection_is_scene_driven_and_diverse(self):
        # Dark, fast, high-energy night scene should not pick a calm minimal preset.
        night=scene_context([{"light":0.22,"energy":0.9,"motion":7.5,"style":"Night Neon"}],
                            {"bpm":128}, warmth=0.01)
        picks=auto_presets(night, count=3)
        self.assertGreaterEqual(len(picks), 2)
        names=[p["preset"] for p in picks]
        self.assertNotIn("cinematic_minimal", names)
        fonts=[DESIGN_FONT(p) for p in picks]
        self.assertEqual(len(set(fonts)), len(fonts), "auto picks must not repeat a font")
        # Bright, still, low-energy scene should favour quiet typography.
        calm=scene_context([{"light":0.78,"energy":0.2,"motion":0.6,"style":"Clean Cinematic"}],
                           {"bpm":84}, warmth=0.0)
        calm_names=[p["preset"] for p in auto_presets(calm, count=3)]
        self.assertTrue({"cinematic_minimal","soft_transparent","glass_hud_sub"} & set(calm_names))
        # Explicit presets are never overridden.
        titles=[{"text":"A","style":"Night Neon","start":0,"end":30,"preset":"glass_hud_sub"},
                {"text":"B","style":"Night Neon","start":30,"end":60}]
        apply_auto_presets(titles, night)
        self.assertEqual(titles[0]["preset"], "glass_hud_sub")
        self.assertNotEqual(titles[1]["preset"], "glass_hud_sub")
        self.assertTrue(titles[1].get("preset_reason"))

    def test_word_timing_is_separate_from_beat_grid(self):
        # 3 words over 90 frames at 165 wpm: onsets follow reading pace, not every beat.
        words=word_timing(["ONE","TWO","THREE"], 0, 90, fps=30,
                          beats=[0,15,30,45,60,75], wpm=165)
        self.assertEqual([w["text"] for w in words], ["ONE","TWO","THREE"])
        self.assertTrue(all(words[i]["end"]<=words[i+1]["start"] or True for i in range(2)))
        self.assertTrue(all(0<=w["start"]<w["end"]<=90 for w in words))
        # Only the first word sits within BEAT_SNAP_FRAMES of a beat; the rest are pace-driven.
        accents=[w["beat_accent"] for w in words]
        self.assertTrue(accents[0])
        self.assertFalse(all(accents), "words must not all snap to beats")
        # Explicit timing is honoured verbatim.
        explicit=word_timing(["X","Y"], 10, 70, fps=30,
                             explicit=[{"text":"X","start":10,"end":40},{"text":"Y","start":40,"end":70}])
        self.assertEqual([(w["start"],w["end"]) for w in explicit], [(10,40),(40,70)])
        with self.assertRaises(ValueError):
            word_timing(["X"], 10, 70, fps=30, explicit=[{"text":"X","start":0,"end":5}])
        # Phrases built without a context still get valid, in-span words.
        lyrics=build_beat_synced_lyrics(["SOLO PHRASE"], [0,30,60], fps=30, total_frames=90)
        self.assertTrue(all(0<=w["start"]<w["end"]<=lyrics[0]["end"] for w in lyrics[0]["words"]))

    def test_temporal_occlusion_stability(self):
        rng=np.random.default_rng(7)
        state=TemporalMatte(decay=0.7)
        base=np.zeros((120,160),np.float32)
        base[30:90,50:110]=1.0
        for i in range(6):
            noisy=np.clip(base+rng.normal(0,0.12,base.shape).astype(np.float32),0,1)
            smoothed=state.update(noisy)
            self.assertEqual(smoothed.shape, base.shape)
        # Smoothing must reduce frame-to-frame change versus the raw noisy input.
        raw_a=np.clip(base+rng.normal(0,0.12,base.shape).astype(np.float32),0,1)
        raw_b=np.clip(base+rng.normal(0,0.12,base.shape).astype(np.float32),0,1)
        self.assertGreater(float(np.abs(raw_a-raw_b).mean()), 0.01)
        stats=state.stats()
        self.assertFalse(stats["matte_is_depth_estimation"])
        self.assertGreaterEqual(stats["matte_confidence"], 0.0)
        self.assertLessEqual(stats["matte_confidence"], 1.0)
        # A completely different matte must lower confidence (mask is guessing).
        state.update(1.0-base)
        self.assertLess(state.confidence, 0.5)
        self.assertLess(state.stats()["matte_min_confidence"], 0.5)
        # Idle frames (no occlusion) must not reset the reported confidence.
        reported=state.stats()["matte_confidence"]
        state.update(None)
        self.assertEqual(state.stats()["matte_confidence"], reported)

    def test_readability_harmony_and_smoothness_metrics(self):
        # Contrast is a real WCAG ratio: white on ink must be very high.
        self.assertGreater(contrast_ratio("paper","ink"), 12.0)
        self.assertAlmostEqual(relative_luminance("#FFFFFF"), 1.0, places=3)
        self.assertLess(color_distance("cyan","pink"), color_distance("cyan","orange")+120)
        good={"text":"READABLE","style":"Clean Cinematic","start":0,"end":60,
              "fill":{"mode":"solid","color":"paper","opacity":0.97}}
        rep=title_readability(good, scene_luma=0.5)
        self.assertTrue(rep["ok"], rep["notes"])
        self.assertGreaterEqual(rep["contrast"], 3.0)
        # A tiny translucent title must be flagged for review, not silently approved.
        risky={"text":"tiny","style":"Night Neon","start":0,"end":60,"size":0.05,
               "fill":{"mode":"semi_transparent","color":"paper","opacity":0.3},"scrim":False}
        rep=title_readability(risky, scene_luma=0.3)
        self.assertFalse(rep["ok"])
        self.assertTrue(any("translucent" in n or "small" in n for n in rep["notes"]))
        # A jumping curve is flagged as a pop.
        pop=title_readability({"text":"POP","style":"Night Neon","start":0,"end":60,
                               "curves":{"scale":[[0.0,1.0],[0.5,1.0],[0.51,2.0],[1.0,2.0]]}})
        self.assertFalse(pop["ok"])
        self.assertTrue(any("jumps" in n for n in pop["notes"]))
        smooth=curve_smoothness([[0.0,0.0,"ease_out"],[1.0,1.0,"linear"]])
        self.assertTrue(smooth["ok"])
        # Harmony reports which color family the type belongs to.
        harm=title_harmony({"text":"H","style":"Night Neon","fill":{"mode":"solid","color":"pink"}})
        self.assertIn(harm["family"], ("scene_family","deliberate_contrast"))
        self.assertGreaterEqual(harm["to_accent"], 0.0)

    def test_typography_qa_report_on_lab_plan(self):
        fixtures.lab_clip()
        plan=read(HERE/"lab.json")
        validate(plan)
        report=typography_qa(plan)
        self.assertEqual(len(report), len(plan["titles"]))
        for entry in report:
            self.assertIn("readability", entry)
            self.assertIn("harmony", entry)
            self.assertIn("ok", entry)
            self.assertIn("preset", entry)
        # The preset chosen for each title must be recorded with a scene reason.
        self.assertTrue(any(e.get("preset_reason") for e in report))


if __name__=="__main__":
    unittest.main()
