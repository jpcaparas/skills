"""Offline, standard-library tests for supercut.py's planning logic (no ffmpeg, no Pillow)."""

import importlib.util
import json
import sys
import tempfile
import unittest
import wave
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("supercut", HERE / "supercut.py")
sc = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = sc  # dataclasses resolves the module through sys.modules on Python 3.11
SPEC.loader.exec_module(sc)

EXAMPLE_PLAN = HERE.parent / "references" / "example-plan.json"
EXAMPLE_MONTAGE = HERE.parent / "references" / "example-montage.json"


def plan(**extra):
    base = {
        "source": "clip.mov",
        "segments": [
            {"id": "hook", "in": 10.0, "out": 11.5, "zoom": {"from": 1.1, "to": 1.3, "focus": [0.5, 0.4]}},
            {"id": "walk", "in": 1.0, "out": 3.0, "speed": 2.0},
            {"id": "react", "in": 4.0, "out": 6.0, "zoom": {"scale": 1.2, "focus": [600, 900]}},
        ],
        "captions": [],
        "sfx": [],
    }
    base.update(extra)
    return base


class ProbeTests(unittest.TestCase):
    def probe(self, **video):
        stream = {"codec_type": "video", "width": 1920, "height": 1080, "avg_frame_rate": "30000/1001"}
        stream.update(video)
        return {"streams": [stream, {"codec_type": "audio"}], "format": {"duration": "34.67"}}

    def test_rotation_swaps_display_size(self):
        info = sc.summarize_probe(self.probe(side_data_list=[{"rotation": -90}]))
        self.assertEqual((info["width"], info["height"]), (1080, 1920))
        self.assertAlmostEqual(info["fps"], 29.97, places=2)
        self.assertTrue(info["has_audio"])

    def test_hlg_and_pq_are_hdr(self):
        self.assertTrue(sc.summarize_probe(self.probe(color_transfer="arib-std-b67"))["hdr"])
        self.assertTrue(sc.summarize_probe(self.probe(color_transfer="smpte2084"))["hdr"])
        self.assertFalse(sc.summarize_probe(self.probe(color_transfer="bt709"))["hdr"])

    def test_canvas_caps_short_side_and_stays_even(self):
        self.assertEqual(sc.canvas_size(2160, 3840), (1080, 1920))
        self.assertEqual(sc.canvas_size(1080, 1920), (1080, 1920))
        w, h = sc.canvas_size(1442, 1080)
        self.assertEqual((w % 2, h % 2), (0, 0))
        self.assertEqual(sc.canvas_size(720, 1280), (720, 1280))


class AnalysisParsingTests(unittest.TestCase):
    def test_parse_silences(self):
        stderr = ("[silencedetect @ 0x1] silence_start: -0.01\n[silencedetect @ 0x1] silence_end: 1.52 | "
                  "silence_duration: 1.53\n[silencedetect @ 0x1] silence_start: 12.4\n"
                  "[silencedetect @ 0x1] silence_end: 13.9 | silence_duration: 1.5\n")
        self.assertEqual(sc.parse_silences(stderr), [(0.0, 1.52), (12.4, 13.9)])

    def test_normalize_transcript_drops_empty_and_rounds(self):
        raw = {"segments": [
            {"start": 2.7212, "end": 4.06, "text": " What's that? ",
             "words": [{"word": " What's", "start": 2.72, "end": 3.1}, {"word": " that?", "start": 3.1, "end": 4.06},
                       {"word": "broken"}]},
            {"start": 5.0, "end": 5.5, "text": "  "},
        ]}
        out = sc.normalize_transcript(raw)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["text"], "What's that?")
        self.assertEqual(out[0]["start"], 2.72)
        self.assertEqual([w["w"] for w in out[0]["words"]], ["What's", "that?"])

    def test_tonemap_chain_prefers_zscale(self):
        self.assertIn("tonemap=hable", sc.tonemap_chain({"zscale", "tonemap", "libplacebo"}))
        self.assertIn("libplacebo", sc.tonemap_chain({"libplacebo"}))
        self.assertIsNone(sc.tonemap_chain({"scale"}))


class ValidationTests(unittest.TestCase):
    def test_valid_plan_has_no_errors(self):
        self.assertEqual(sc.validate_plan(plan(), duration=30), [])

    def test_example_plan_validates(self):
        example = json.loads(EXAMPLE_PLAN.read_text())
        self.assertEqual(sc.validate_plan(example), [])

    def test_catches_common_mistakes(self):
        bad = plan(
            segments=[
                {"id": "a", "in": 5, "out": 4},
                {"id": "a", "in": 1, "out": 2, "speed": 9},
                {"id": "b", "in": 1, "out": 40, "zoom": {"scale": 5}},
            ],
            captions=[
                {"seg": "nope", "style": "line", "text": "hi"},
                {"seg": "a", "style": "shout", "text": ""},
                {"seg": "b", "from": 99, "style": "pop", "text": "x"},
            ],
            sfx=[{"sound": "airhorn", "before": "zzz"}, {"sound": "pop"}],
            end_card={"seconds": 20},
        )
        errors = "\n".join(sc.validate_plan(bad, duration=30))
        for needle in ("'out' must be after 'in'", "duplicate id", "speed 9", "outside the source",
                       "zoom needs 'focus'", "zoom factors", "unknown seg 'nope'", "style must be",
                       "empty text", "source time outside segment", "sound must be", "unknown segment 'zzz'",
                       "needs one of before", "needs 'still'", "seconds must be"):
            self.assertIn(needle, errors)

    def test_per_source_durations(self):
        p = plan()
        p["segments"].append({"id": "b_roll", "source": "other.mp4", "in": 2, "out": 9})
        p["end_card"] = {"still": 8, "source": "other.mp4"}
        self.assertEqual(sc.validate_plan(p, durations={"clip.mov": 30, "other.mp4": 10}), [])
        errors = "\n".join(sc.validate_plan(p, durations={"clip.mov": 30, "other.mp4": 5}))
        self.assertIn("segments[3]: 2.0-9.0 is outside the source (0-5)", errors)
        self.assertIn("end_card: 'still' is outside the source", errors)
        p["segments"][0]["source"] = ""
        self.assertIn("'source' must be a file path", "\n".join(sc.validate_plan(p)))

    def test_empty_segments(self):
        self.assertEqual(sc.validate_plan({"segments": []}), ["plan needs a non-empty 'segments' list"])


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.tl = sc.Timeline(plan()["segments"], 30)

    def test_frames_and_starts(self):
        self.assertEqual([s.frames for s in self.tl.segs], [45, 30, 60])
        self.assertEqual([s.start for s in self.tl.segs], [0.0, 1.5, 2.5])
        self.assertAlmostEqual(self.tl.body_seconds, 4.5)

    def test_map_applies_speed_and_clamps(self):
        self.assertAlmostEqual(self.tl.map("walk", 2.0), 1.5 + 0.5)
        self.assertAlmostEqual(self.tl.map("walk", 99), 1.5 + 1.0)
        self.assertAlmostEqual(self.tl.map("react", 0), 2.5)
        self.assertAlmostEqual(self.tl.end("react"), 4.5)

    def test_caption_windows(self):
        caps = [
            {"seg": "walk", "until_seg": "react", "style": "label", "text": "Mission"},
            {"seg": "react", "from": 4.5, "to": 5.0, "style": "line", "text": "Wow"},
            {"seg": "hook", "from": 10.2, "style": "title", "text": "HEY"},
            {"seg": "react", "from": 4.1, "seconds": 0.5, "style": "pop", "text": "YAY"},
        ]
        w = sc.caption_windows(plan(captions=caps), self.tl)
        self.assertEqual((w[0]["t0"], w[0]["t1"]), (1.5, 4.5))
        self.assertAlmostEqual(w[1]["t0"], 3.0)
        self.assertAlmostEqual(w[1]["t1"], 3.5 + sc.LINE_HOLD)
        self.assertAlmostEqual(w[2]["t0"], 0.2)
        self.assertAlmostEqual(w[2]["t1"], 1.5)
        self.assertAlmostEqual(w[3]["t1"] - w[3]["t0"], 0.5)

    def test_sfx_events(self):
        p = plan(
            captions=[{"seg": "hook", "from": 10.2, "style": "title", "text": "HEY"},
                      {"seg": "react", "from": 4.0, "style": "line", "text": "no pop"}],
            sfx=[{"sound": "whoosh", "before": "walk"}, {"sound": "pop", "at_start": "react", "volume": 0.3},
                 {"sound": "whoosh", "before": "walk", "offset": 0.2}],
            end_card={"still": 5.0},
        )
        events = sc.sfx_events(p, self.tl, sc.caption_windows(p, self.tl))
        sounds = [(e["sound"], e["t"]) for e in events]
        self.assertIn(("whoosh", round(1.5 - sc.WHOOSH_LEAD, 3)), sounds)
        self.assertIn(("whoosh", round(1.5 - sc.WHOOSH_LEAD + 0.2, 3)), sounds)
        self.assertIn(("pop", 0.2), sounds)
        self.assertIn(("pop", 2.5), sounds)
        self.assertIn(("shutter", 4.5), sounds)
        self.assertIn(("chime", 4.8), sounds)
        self.assertEqual(sum(1 for s, _ in sounds if s == "pop"), 2)
        self.assertEqual(events, sorted(events, key=lambda e: e["t"]))

    def test_auto_sounds_can_be_disabled(self):
        p = plan(captions=[{"seg": "hook", "style": "pop", "text": "X"}], end_card={"still": 1},
                 auto_pop=False, auto_end_sfx=False)
        self.assertEqual(sc.sfx_events(p, self.tl, sc.caption_windows(p, self.tl)), [])


class FilterTests(unittest.TestCase):
    def test_crop_box_clamps_inside_frame(self):
        cw, ch, x0, y0 = sc.crop_box(1.5, 1070, 10, 1080, 1920)
        self.assertEqual((cw, ch), (720, 1280))
        self.assertEqual((x0, y0), (1080 - 720, 0))
        cw, ch, x0, y0 = sc.crop_box(1.25, 540, 960, 1080, 1920)
        self.assertTrue(0 <= x0 <= 1080 - cw and 0 <= y0 <= 1920 - ch)
        self.assertEqual((cw % 2, ch % 2), (0, 0))

    def test_frac_or_px(self):
        self.assertEqual(sc.frac_or_px(0.5, 1080), 540)
        self.assertEqual(sc.frac_or_px(724, 1080), 724)

    def test_look_filter(self):
        self.assertIsNone(sc.look_filter(None))
        self.assertEqual(sc.look_filter({}), "eq=contrast=1.06:saturation=1.18:gamma=0.97")
        self.assertIn("saturation=1.3", sc.look_filter({"saturation": 1.3}))

    def test_segment_filtergraphs(self):
        tl = sc.Timeline(plan()["segments"], 30)
        hook, walk, react = (sc.segment_filtergraph(s, (1080, 1920), 30, "eq=contrast=1", True) for s in tl.segs)
        self.assertIn("zoompan=z='1.1+(1.3-1.1)*on/44'", hook)
        self.assertIn("trim=start=10.0:end=11.5", hook)
        self.assertIn("force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920", walk)
        self.assertIn("atempo=2.0", walk)
        self.assertNotIn("atempo", react)
        self.assertIn("crop=", react)
        self.assertIn("[0:a]", react)
        silent = sc.segment_filtergraph(tl.segs[1], (1080, 1920), 30, None, False)
        self.assertIn("[1:a]", silent)
        self.assertNotIn("eq=", silent)
        self.assertIn("atrim=end=1.000000", silent)

    def test_easing_endpoints(self):
        self.assertAlmostEqual(sc.ease_out_back(1.0), 1.0)
        self.assertAlmostEqual(sc.ease_out_back(0.0), 0.0)
        self.assertAlmostEqual(sc.ease_out_cubic(2.0), 1.0)
        self.assertEqual(sc.hex_rgba("#FFD43B"), (255, 212, 59, 255))


def montage(**extra):
    base = {
        "canvas": "portrait",
        "segments": [
            {"id": "intro", "color": "#FF6B6B", "seconds": 1.5},
            {"id": "clip", "source": "party.mov", "in": 2.0, "out": 4.0, "transition": "flash"},
            {"id": "cake", "image": "cake.heic", "transition": {"type": "slide", "seconds": 0.5}},
            {"id": "hug", "image": "hug.jpg", "fit": "polaroid", "seconds": 2.0, "transition": "fade"},
        ],
    }
    base.update(extra)
    return base


class MixedMediaTests(unittest.TestCase):
    def test_seg_kind_and_default_lengths(self):
        segs = montage()["segments"]
        self.assertEqual([sc.seg_kind(s) for s in segs], ["color", "video", "photo", "photo"])
        self.assertEqual([sc.seg_seconds(s) for s in segs], [1.5, 2.0, sc.PHOTO_SECONDS, 2.0])
        self.assertEqual(sc.media_kind(Path("a/IMG_1.HEIC")), "photo")
        self.assertEqual(sc.media_kind(Path("b.MOV")), "video")
        self.assertIsNone(sc.media_kind(Path("notes.txt")))

    def test_example_montage_validates(self):
        example = json.loads(EXAMPLE_MONTAGE.read_text())
        self.assertEqual(sc.validate_plan(example), [])
        tl = sc.Timeline(example["segments"], 30, sc.plan_beat(example))
        self.assertEqual(len(tl.segs), len(example["segments"]))

    def test_montage_validates_without_top_level_source(self):
        self.assertEqual(sc.validate_plan(montage(), durations={"party.mov": 10}), [])

    def test_video_segment_needs_some_source(self):
        p = montage()
        del p["segments"][1]["source"]
        self.assertIn("video segment needs 'source'", "\n".join(sc.validate_plan(p)))

    def test_mixed_media_mistakes(self):
        p = montage(canvas="cinema", music={"volume": 4, "tempo": 400})
        p["segments"][0]["transition"] = "fade"
        p["segments"][0]["color"] = "red"
        p["segments"][2]["fit"] = "stretch"
        p["segments"][2]["seconds"] = 60
        p["segments"][2]["zoom"] = {"from": 1.0, "to": 5}
        p["segments"][3]["transition"] = "boing"
        p["segments"].append({"id": "short", "image": "x.jpg", "seconds": 0.4, "transition": "fade"})
        p["end_card"] = {"caption": "hi"}
        errors = "\n".join(sc.validate_plan(p))
        for needle in ("canvas must be one of", "first segment cannot have a transition", "color must look like",
                       "fit must be one of", "seconds must be 0.3-20", "photo zoom needs", "unknown transition 'boing'",
                       "transition of 0.4s must be", "end_card: needs 'still'", "music: needs 'builtin'",
                       "music: volume", "music: tempo"):
            self.assertIn(needle, errors)
        p = montage(music={"file": "song.m4a", "beat_sync": True})
        self.assertIn("beat_sync with a file needs its 'tempo'", "\n".join(sc.validate_plan(p)))

    def test_end_card_from_photo(self):
        p = montage(end_card={"image": "hug.jpg", "caption": "Best day"})
        self.assertEqual(sc.validate_plan(p, durations={"party.mov": 10}), [])

    def test_resolve_fit(self):
        portrait = (1080, 1920)
        self.assertEqual(sc.resolve_fit("auto", (1170, 2532), portrait), "cover")
        self.assertEqual(sc.resolve_fit("auto", (3024, 4032), portrait), "cover")
        self.assertEqual(sc.resolve_fit("auto", (3000, 3000), portrait), "blur")
        self.assertEqual(sc.resolve_fit("auto", (4032, 3024), portrait), "blur")
        self.assertEqual(sc.resolve_fit("auto", (4032, 3024), (1920, 1080)), "cover")
        self.assertEqual(sc.resolve_fit("polaroid", (10, 10), portrait), "polaroid")

    def test_square_box(self):
        self.assertEqual(sc.square_box((4000, 3000), [0.5, 0.5], 0.5), (1250, 750, 2750, 2250))
        self.assertEqual(sc.square_box((4000, 3000), [0.0, 0.0], 0.5), (0, 0, 1500, 1500))
        x0, y0, x1, y1 = sc.square_box((3024, 4032), [0.9, 0.99], 800)
        self.assertEqual((x1 - x0, y1 - y0), (800, 800))
        self.assertTrue(x1 <= 3024 and y1 <= 4032)
        self.assertEqual(sc.square_box((1000, 500), [0.5, 0.5], 5000), (250, 0, 750, 500))

    def test_default_output_sits_beside_the_first_source(self):
        base = Path("/plans")
        self.assertEqual(sc.default_output(plan(), base, 1), Path("/plans/clip fun cut.mp4"))
        self.assertEqual(sc.default_output(montage(), base, 3), Path("/plans/party supercut.mp4"))
        p = montage(source="/media/day/IMG_1.MOV")
        self.assertEqual(sc.default_output(p, base, 4), Path("/media/day/IMG_1 supercut.mp4"))
        self.assertEqual(sc.default_output({"segments": [{"id": "c", "color": "#000000"}]}, base, 0),
                         Path("/plans/supercut.mp4"))

    def test_decide_canvas(self):
        self.assertEqual(sc.decide_canvas({"canvas": "square"}, (1920, 1080), None), (1080, 1080))
        self.assertEqual(sc.decide_canvas({"canvas": [721, 1281]}, None, None), (720, 1280))
        self.assertEqual(sc.decide_canvas({}, (2160, 3840), (4032, 3024)), (1080, 1920))
        self.assertEqual(sc.decide_canvas({}, None, (4032, 3024)), (1920, 1080))
        self.assertEqual(sc.decide_canvas({}, None, (3000, 3000)), (1080, 1080))
        self.assertEqual(sc.decide_canvas({}, None, None), (1080, 1920))


class TransitionTests(unittest.TestCase):
    def test_transition_spec(self):
        self.assertIsNone(sc.transition_spec(None))
        self.assertIsNone(sc.transition_spec("cut"))
        self.assertEqual(sc.transition_spec("fade"), ("fade", "fade", 0.4))
        self.assertEqual(sc.transition_spec("flash"), ("flash", "fadewhite", 0.25))
        self.assertEqual(sc.transition_spec({"type": "slide", "seconds": 0.6}), ("slide", "slideleft", 0.6))
        self.assertEqual(sc.transition_spec("xfade:diagtl"), ("xfade:diagtl", "diagtl", 0.4))
        self.assertEqual(sc.transition_spec("boing"), ("boing", None, 0.4))

    def test_transitions_overlap_segments(self):
        tl = sc.Timeline(montage()["segments"], 30)
        self.assertEqual([s.frames for s in tl.segs], [45, 60, 75, 60])
        self.assertEqual([s.trans_frames for s in tl.segs], [0, 8, 15, 12])
        self.assertEqual([s.start_frame for s in tl.segs], [0, 37, 82, 145])
        self.assertEqual(tl.body_frames, 205)
        self.assertAlmostEqual(tl.map("cake", 1.0), 82 / 30 + 1.0)
        self.assertAlmostEqual(tl.map("clip", 3.0), 37 / 30 + 1.0)

    def test_beat_sync_snaps_stills_to_the_beat(self):
        segs = [{"id": "v", "source": "a.mov", "in": 1.0, "out": 2.1},
                {"id": "p", "image": "a.jpg"},
                {"id": "q", "image": "b.jpg", "seconds": 0.3}]
        tl = sc.Timeline(segs, 30, beat=0.5)
        self.assertEqual(tl.segs[0].frames, 33)
        self.assertEqual(tl.segs[1].frames, 72)
        self.assertEqual((tl.segs[1].start_frame + tl.segs[1].frames) % 15, 0)
        self.assertGreaterEqual(tl.segs[2].frames, 15)
        self.assertEqual(tl.body_frames % 15, 0)
        self.assertIsNone(sc.plan_beat({"music": {"builtin": True}}))
        self.assertEqual(sc.plan_beat({"music": {"builtin": True, "beat_sync": True}}), 0.5)
        self.assertEqual(sc.plan_beat({"music": {"file": "x.wav", "tempo": 100, "beat_sync": True}}), 0.6)

    def test_join_chains(self):
        hard = sc.Timeline(plan()["segments"], 30)
        chains, v, a = sc.join_chains(hard.segs, 30, end_card=True)
        self.assertEqual(chains, ["[0:v][0:a][1:v][1:a][2:v][2:a][3:v][3:a]concat=n=4:v=1:a=1[bv][ba]"])
        tl = sc.Timeline(montage()["segments"], 30)
        chains, v, a = sc.join_chains(tl.segs, 30, end_card=True)
        text = ";".join(chains)
        self.assertIn("[v0][v1]xfade=transition=fadewhite:duration=0.266667:offset=1.233333[vx1]", text)
        self.assertIn("[ax1][a2]acrossfade=d=0.500000", text)
        self.assertIn("[vx3][v4]concat=n=2:v=1:a=0[vx4]", text)
        self.assertEqual((v, a), ("vx4", "ax4"))

    def test_transition_sounds(self):
        tl = sc.Timeline(montage()["segments"], 30)
        events = sc.sfx_events(montage(), tl, [])
        sounds = {(e["sound"], e["t"]) for e in events}
        self.assertIn(("shutter", round(37 / 30 + 8 / 30 * 0.3, 3)), sounds)
        self.assertIn(("whoosh", round(82 / 30 + 0.25 - sc.WHOOSH_LEAD, 3)), sounds)
        self.assertEqual(len(events), 2)
        self.assertEqual(sc.sfx_events(montage(auto_transition_sfx=False), tl, []), [])

    def test_captions_clear_transitions(self):
        p = montage(captions=[{"seg": "clip", "style": "label", "text": "Party"},
                              {"seg": "clip", "from": 2.5, "to": 3.9, "style": "line", "text": "Yes"},
                              {"seg": "intro", "until_seg": "clip", "style": "label", "text": "Intro"}])
        tl = sc.Timeline(p["segments"], 30)
        self.assertAlmostEqual(tl.visible_start("clip"), 45 / 30)
        self.assertAlmostEqual(tl.visible_end("clip"), 82 / 30)
        self.assertAlmostEqual(tl.visible_end("hug"), tl.end("hug"))
        w = sc.caption_windows(p, tl)
        self.assertEqual((w[0]["t0"], w[0]["t1"]), (1.5, round(82 / 30, 3)))
        self.assertEqual(w[1]["t1"], round(82 / 30, 3))
        self.assertEqual(w[2]["t1"], round(82 / 30, 3))

    def test_photo_caption_times_are_seconds_into_the_photo(self):
        p = montage(captions=[{"seg": "cake", "from": 0.5, "style": "pop", "text": "CAKE!"}])
        self.assertEqual(sc.validate_plan(p, durations={"party.mov": 10}), [])
        w = sc.caption_windows(p, sc.Timeline(p["segments"], 30))
        self.assertAlmostEqual(w[0]["t0"], round(82 / 30 + 0.5, 3))
        self.assertAlmostEqual(w[0]["t1"], round((145) / 30, 3))


class MusicTests(unittest.TestCase):
    def test_music_notes_schedule(self):
        notes = sc.music_notes(120, 8)
        self.assertEqual(notes, sorted(notes))
        self.assertTrue(all(0 <= n[0] < 16 for n in notes))
        voices = [n[1] for n in notes]
        self.assertEqual(voices.count("kick"), 16)
        self.assertEqual(voices.count("clap"), 16)
        self.assertEqual(voices.count("pluck"), 64)
        first_bar = {n[2] for n in notes if n[1] == "pluck" and n[0] < 2}
        self.assertEqual(first_bar, {72, 76, 79, 84})

    def test_music_spec_defaults(self):
        self.assertIsNone(sc.music_spec({}))
        spec = sc.music_spec({"music": {"builtin": True}})
        self.assertEqual((spec["tempo"], spec["volume"], spec["duck"]), (sc.MUSIC_TEMPO, 0.3, True))
        self.assertNotIn("builtin", sc.music_spec({"music": {"file": "song.m4a"}}))

    def test_synth_loop_writes_a_seamless_stereo_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = sc.synth_music_loop(Path(tmp) / "bed.wav", tempo=120, bars=1, rate=8000)
            with wave.open(str(out)) as w:
                self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()), (2, 2, 8000))
                self.assertEqual(w.getnframes(), 16000)
                data = w.readframes(w.getnframes())
            self.assertGreater(max(data), 0)


class ScanHelperTests(unittest.TestCase):
    def test_parse_capture_time(self):
        self.assertEqual(sc.parse_capture_time("2026:11:29 14:03:12"), datetime(2026, 11, 29, 14, 3, 12))
        local = datetime(2026, 11, 29, 1, 3, 12, tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
        self.assertEqual(sc.parse_capture_time("2026:11:29 14:03:12", "+13:00"), local)
        self.assertEqual(sc.parse_capture_time("2026-11-29T14:03:12+1300"), local)
        self.assertEqual(sc.parse_capture_time("2026-11-29T01:03:12.000000Z"), local)
        self.assertIsNone(sc.parse_capture_time("yesterday"))
        self.assertIsNone(sc.parse_capture_time(None))

    def test_content_key_finds_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = (Path(tmp) / n for n in ("IMG_1.HEIC", "IMG_1 2.HEIC", "IMG_2.HEIC"))
            a.write_bytes(b"x" * 5000)
            b.write_bytes(b"x" * 5000)
            c.write_bytes(b"x" * 4999 + b"y")
            self.assertEqual(sc.content_key(a), sc.content_key(b))
            self.assertNotEqual(sc.content_key(a), sc.content_key(c))


if __name__ == "__main__":
    unittest.main()
