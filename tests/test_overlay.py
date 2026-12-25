"""Big words, floating pictures, doodles and zooms. No video, model or network needed."""
import contextlib, io, json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import compose, overlay, reel, reframe, sound
from studio.util import *

FONT = ROOT / "brand/fonts/BricolageGrotesque-ExtraBold.ttf"
FULL, BANDED, SQUARE = FRAMES["full"], FRAMES["panel"], FRAMES["square"]


def words(text, step=.4):
    return [{"w": w, "a": round(i * step, 2), "b": round(i * step + .3, 2)} for i, w in enumerate(text.split())]


def quiet(f, *a, **k):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        r = f(*a, **k)
    return r, err.getvalue()


def say(lines, heard, t=0, speech=30, **k):
    x = {"kind": "words", "lines": lines, "t": t, "end": t + k.get("hold", 3)} | k
    overlay.check(1, x)
    _, notes = quiet(overlay.timing, 1, x, heard, speech, reel.locate)
    return x, notes


class BigWords(unittest.TestCase):
    ws = words("I could not pay for idli next time. We moved on after that.")

    def test_each_word_appears_when_it_is_said(self):
        x, notes = say(["I could not", "*PAY* for *IDLI*"], self.ws)
        self.assertEqual([(w["w"], w["big"], w["t"]) for r in x["lines"] for w in r],
                         [("I", False, 0), ("could", False, .4), ("not", False, .8), ("PAY", True, 1.2), ("for", False, 1.6), ("IDLI", True, 2.0)])
        self.assertAlmostEqual(x["end"], 3.0, 1)
        self.assertEqual(notes, "")

    def test_stars_can_cover_several_words_and_punctuation(self):
        x, _ = say(["could *not pay*, for"], self.ws)
        self.assertEqual([(w["w"], w["big"]) for w in x["lines"][0]], [("could", False), ("not", True), ("pay,", True), ("for", False)])

    def test_malayalam_follows_its_own_cue(self):
        x, notes = say(["മുടിയിൽ *STRUCTURE*", {"text": "തോന്നിയില്ല", "on": "next time"}], self.ws)
        ts = [w["t"] for r in x["lines"] for w in r]
        self.assertEqual(ts[2], 2.4)
        self.assertEqual(ts, sorted(ts))
        self.assertGreater(x["end"], ts[-1] + .5)
        self.assertEqual(notes, "")                             # another language can't be compared, so no false alarm

    def test_words_never_said_are_reported(self):
        self.assertIn("don't match", say(["He stole all the *MONEY*"], self.ws)[1])
        self.assertEqual(say(["IDLI: I could not *PAY*"], self.ws)[1], "")        # another order is fine

    def test_empty_line_is_explained(self):
        with self.assertRaisesRegex(StudioError, "no text"):
            say([""], self.ws)

    def test_captions_step_aside_and_come_back_with_whole_sentences(self):
        big = [{"t": 0, "end": 3.4}]                           # "We" is said at 3.2, just before the big words leave
        got = compose.captions(self.ws, {}, True, False, big)
        self.assertEqual(" ".join(w["w"] for g, _, _ in got for w in g), "We moved on after that.")
        self.assertGreaterEqual(got[0][1], 3.4)
        self.assertEqual(compose.captions(self.ws, {}, True, False, []), compose.groups(self.ws, {}, True))
        got = compose.captions(self.ws, {}, True, False, [{"t": 3.2, "end": 9}])
        self.assertTrue(all(t1 <= 3.2 for _, _, t1 in got))

    def test_room_is_found_off_the_face(self):
        x, _ = say(["The employees", "who were *FIRED*"], words("The employees who were fired"))
        for area, faces in ((FULL, [[330, 420, 420, 520]]), (FULL, []), (BANDED, [[150, 560, 220, 260]]), (BANDED, [[700, 560, 220, 260]]), (BANDED, []),
                            (SQUARE, [[400, 520, 260, 330]]), (SQUARE, [])):
            for place in overlay.SIDES:
                (side, box, most), _ = quiet(overlay.region, x | {"place": place}, faces, area, FONT)
                self.assertTrue(box[0] >= area[0] and box[0] + box[2] <= area[0] + area[2], (area, place, box))
                self.assertTrue(box[1] >= area[1] and box[1] + box[3] <= area[1] + area[3], (area, place, box))
                if place == "auto":
                    self.assertEqual(overlay.hidden(box, faces), 0)
        x, _ = say(["who were", "*FIRED*"], words("who were fired"))         # short enough to fit beside the speaker
        self.assertEqual(overlay.region(x, [[150, 560, 220, 260]], BANDED, FONT)[0], "right")
        self.assertEqual(overlay.region(x, [[700, 560, 220, 260]], BANDED, FONT)[0], "left")


class Floating(unittest.TestCase):
    def test_pictures_keep_off_faces_and_each_other(self):
        for area, face in ((FULL, [330, 420, 420, 520]), (BANDED, [420, 560, 220, 260]), (SQUARE, [420, 520, 260, 330])):
            taken = []
            for place in ("auto", "left", "right", "auto"):
                x, y = overlay.spot(200, 200, place, [face], taken, area)
                self.assertEqual(overlay.hidden((x, y, 200, 200), [face]), 0)
                self.assertTrue(all(overlay.overlap((x, y, 200, 200), q) < .05 for q in taken), (area, place, x, y, taken))
                self.assertTrue(area[0] <= x and x + 200 <= area[0] + area[2] and area[1] <= y and y + 200 <= area[1] + area[3])
                taken.append((x, y, 200, 200))

    def test_doodles_prefer_empty_space_to_the_shoulder(self):
        x, y = overlay.spot(255, 255, "auto", [[420, 520, 200, 260]], [], SQUARE)
        self.assertLess(y + 255 / 2, 520 + 260 * 1.2)

    def test_every_doodle_is_drawable(self):
        for name in overlay.DOODLES:
            x = {"kind": "doodle", "draw": name}
            overlay.check(1, x)
            self.assertIn("<path", overlay.doodle_svg(x))
        x = {"kind": "doodle", "draw": ["M20 20L180 180", "* M20 180L180 20"]}
        overlay.check(1, x)
        self.assertEqual(overlay.doodle_svg(x).count("<path"), 2)

    def test_mistakes_are_explained(self):
        for bad, why in (({"kind": "doodle", "draw": "unicorn"}, "Ready ones: sad-person"), ({"kind": "doodle", "draw": ['M0 0"/><script>']}, "SVG paths"),
                         ({"kind": "float", "file": "a.png", "place": "middle"}, "place must be"), ({"kind": "float", "file": "a.png", "size": 3}, "size must be"),
                         ({"kind": "zoom", "to": 9}, "between"), ({"kind": "zoom", "to": "big"}, "how much larger"), ({"kind": "words", "lines": ["a"], "look": "x"}, "look must be")):
            with self.assertRaisesRegex(StudioError, why):
                overlay.check(1, bad)

    def test_solid_background_is_reported(self):
        import cv2, numpy as np
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for name, img, note in (("solid.png", np.zeros((20, 40, 3), np.uint8), True), ("clear.png", np.zeros((20, 40, 4), np.uint8), False)):
                cv2.imwrite(str(t / name), img)
                (_, shape), notes = quiet(overlay.picture, 1, {"path": str(t / name), "file": name}, t)
                self.assertEqual((shape, "see-through" in notes), (2, note))


class Zoom(unittest.TestCase):
    def test_goes_in_and_comes_back(self):
        for speed in ("quick", "slow"):
            z = [(1, 4, 1.3, speed)]
            self.assertEqual([round(overlay.zoom_at(t, z), 3) for t in (0, 1, 4, 9)], [1, 1, 1, 1])
            self.assertAlmostEqual(max(overlay.zoom_at(1 + i / 30, z) for i in range(90)), 1.3, 2)
            steps = [overlay.zoom_at(i / 30, z) for i in range(150)]
            self.assertLess(max(abs(a - b) for a, b in zip(steps, steps[1:])), .06)     # no jumps
        self.assertGreater(overlay.zoom_at(1.5, [(1, 4, 1.3, "quick")]), overlay.zoom_at(1.5, [(1, 4, 1.3, "slow")]))

    def test_face_stays_put_and_the_window_stays_inside(self):
        for box in ([600, 150, 150, 180], [0, 0, 100, 100], [1200, 560, 80, 100], None):
            v = reframe.window(box, 1280, 632, 1080 / 800)
            x, y, cw, ch = reframe.closer(v, box, 1.4)
            self.assertTrue(x >= v[0] - .01 and y >= v[1] - .01 and x + cw <= v[0] + v[2] + .01 and y + ch <= v[1] + v[3] + .01)
            self.assertAlmostEqual(cw / ch, v[2] / v[3], 3)
            if box:
                cx = box[0] + box[2] / 2
                self.assertAlmostEqual((cx - v[0]) / v[2], (cx - x) / cw, 3)

    def test_graphics_know_the_face_is_larger(self):
        s = [{"f0": 0, "f1": 300, "faces": [[400, 400, 200, 200]], "zooms": [(2, 4, 1.5, "quick")]}]
        self.assertEqual(overlay.faces_during(s, 0, 1), [[400, 400, 200, 200]])
        self.assertEqual(overlay.faces_during(s, 2, 3), [[350, 350, 300, 300]])


class InAReel(unittest.TestCase):
    ws = words("The employees who were fired are now being hired again and that was a surprise to everyone here today.")

    def plan(self, d, anims, **k):
        reel.save_yaml(d / "reel.yaml", {"video": "v", "type": "mixed", "segments": [{"from": 0, "to": 8}], "trim_pauses": 0, "end_card": False, "animations": anims} | k)
        with mock.patch.object(reel, "prepare", lambda v: ({"duration": 8}, {"words": self.ws, "silences": [], "exact_words": True}, d)):
            return quiet(reel.plan, d)

    def test_doodles_and_zooms_share_the_screen_with_words(self):
        with tempfile.TemporaryDirectory() as t:
            p, notes = self.plan(Path(t), [{"kind": "words", "lines": ["who were *FIRED*"], "on": "who were", "hold": 3}, {"kind": "doodle", "draw": "robot", "on": "fired"},
                                           {"kind": "zoom", "on": "who were"}, {"kind": "doodle", "draw": "coin", "on": "fired"}])
            self.assertEqual({a["kind"]: round(a["t"], 2) for a in p["anims"]}, {"words": .8, "zoom": .8, "doodle": 1.6})
            self.assertEqual(notes, "")
            self.assertAlmostEqual(next(a for a in p["anims"] if a["kind"] == "words")["end"], 3.8, 2)

    def test_page_holds_every_part_and_its_code_is_valid(self):
        spans = [{"f0": 0, "f1": 240, "faces": [[330, 420, 420, 520]], "zooms": []}]
        anims = [{"kind": "words", "lines": ["The <b>employees", "മുടിയിൽ *FIRED*"], "at": 0}, {"kind": "doodle", "draw": "idli", "at": 1}, {"kind": "zoom", "at": 1}]
        for style in ("full", "panel", "square"):
            with tempfile.TemporaryDirectory() as t:
                p, _ = self.plan(Path(t), anims, style=style, headline=["One"])
                quiet(compose.build, p, spans, Path(t))
                page = (Path(t) / "index.html").read_text()
                self.assertIn("&lt;b&gt;employees", page)
                self.assertNotIn("<b>employees", page)
                for x in ('class="words glow"', 'say("#a0"', 'stick("#a1"', 'id="wob2"', "font-family:Other"):
                    self.assertIn(x, page)
                if shutil.which("node"):
                    js = page.split("</div><script>")[1].split("</script>")[0]
                    r = subprocess.run(["node", "--check", "-"], input=js, capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, r.stderr)

    def test_type_sets_up_a_new_reel(self):
        meta = {"duration": 8, "video_path": "/x/ep.mp4"}
        for kind, style, want in (("mixed", None, "full"), ("spotlight", None, "full"), ("trailer", None, "square"), ("trailer", "panel", "panel"), ("doodle", None, "square"), ("doodle", "full", "full"), ("mixed", "square", "square")):
            with tempfile.TemporaryDirectory() as t, mock.patch.object(reel, "ROOT", Path(t)), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch.object(reel, "prepare", lambda v: (meta, {"words": self.ws}, Path(t))):
                got = load_yaml(reel.new("ep.mp4", ["0-7"], "a", kind, style=style) / "reel.yaml")
            self.assertEqual((got["type"], got["style"], got["progress_bar"], got.get("channel_name", False)), (kind, want, kind == "mixed", kind == "spotlight"))
        self.assertEqual({k.get("style", "full") for k in reel.TYPES.values()} - reel.STYLES, set())

    def test_types_say_what_is_missing(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIn("no big words or floating pictures", self.plan(Path(t), [], type="spotlight")[1])
            notes = self.plan(Path(t), [], type="trailer", style="square")[1]
            self.assertIn("three or more", notes)
            self.assertIn("no big words", notes)
            notes = self.plan(Path(t), [], type="doodle", style="square")[1]
            self.assertIn("no doodles", notes)
            self.assertNotIn("three or more", notes)        # one story, so one part is fine
            self.assertNotIn("no doodles", self.plan(Path(t), [{"kind": "doodle", "draw": "coin", "at": 1}], type="doodle", style="square")[1])

    def test_nothing_hangs_over_into_the_next_moment(self):
        two = [{"from": 0, "to": 2.4}, {"from": 4, "to": 8}]
        anims = [{"kind": "words", "lines": ["who were *FIRED*"], "on": "who were"}, {"kind": "doodle", "draw": "coin", "on": "fired"}, {"kind": "doodle", "draw": "bulb", "on": "fired", "hold": 2}]
        with tempfile.TemporaryDirectory() as t:
            p, _ = self.plan(Path(t), anims, segments=two)
            self.assertEqual({str(a.get("draw")): round(a["end"], 1) for a in p["anims"]}, {"None": 2.4, "coin": 2.4, "bulb": 3.6})
            late = [{"kind": "doodle", "draw": "coin", "at": 2.0}]
            self.assertAlmostEqual(self.plan(Path(t), late, segments=two)[0]["anims"][0]["end"], 2.8)       # seen for a moment, then gone
            p, _ = self.plan(Path(t), anims[:2])
            self.assertGreater(min(a["end"] for a in p["anims"]), 2.4)

    def test_a_blurred_speaker_may_be_covered(self):
        import numpy as np
        s = [{"f0": 0, "f1": 300, "faces": [[400, 400, 200, 200]], "zooms": [], "blurs": [(2, 4)]}]
        self.assertEqual((overlay.faces_during(s, 2, 4), len(overlay.faces_during(s, 1, 4))), ([], 1))
        pic = np.zeros((192, 108, 3), np.uint8); pic[:, 54:] = 200
        self.assertTrue((reframe.soften(pic, 0) == pic).all())
        self.assertLess(int(reframe.soften(pic, 1)[96, 60, 0]), 150)
        with tempfile.TemporaryDirectory() as t, self.assertRaisesRegex(StudioError, "does nothing"):
            self.plan(Path(t), [{"kind": "zoom", "at": 1, "blur": True}])

    def test_name_and_logo_are_on_screen_all_the_time(self):
        spans = [{"f0": 0, "f1": 240, "faces": [], "zooms": []}]
        for k, inside_, outside in (({"channel_name": True}, 'id="handle">/me &amp; you<', 'id="mark"'), ({"style": "square", "channel_name": True}, 'id="mark"', 'id="handle"')):
            with tempfile.TemporaryDirectory() as t:
                p, _ = self.plan(Path(t), [{"kind": "name", "text": "A", "at": 1}, {"kind": "number", "value": "4", "at": 5}], **k)
                p["brand"]["handle"] = "/me & you"
                quiet(compose.build, p, spans, Path(t))
                page = (Path(t) / "index.html").read_text()
                self.assertIn(inside_, page)
                self.assertNotIn(outside, page)

    def test_sounds_can_be_chosen(self):
        self.assertTrue({"words", "float", "doodle", "zoom"} <= set(sound.CUE))
        with tempfile.TemporaryDirectory() as t, self.assertRaisesRegex(StudioError, "must be one of"):
            self.plan(Path(t), [{"kind": "doodle", "draw": "coin", "at": 1, "sound": "bang"}])


class LogoAnimation(unittest.TestCase):
    def test_still_logo_swaps_on_the_same_frame(self):
        for d in (9.013, 9.5167, 9.98):
            p = {"brand": {"panel": {"logo_video": "x.mp4"}}, "anims": [], "speech": 70}
            with mock.patch.object(reframe, "inside", lambda *a: FONT), mock.patch.object(reframe, "probe", lambda v: {"duration": d}), \
                 mock.patch.object(reframe, "frames", lambda *a: None):
                plays = reframe.panel_logo(p)
            self.assertGreater(len(plays), 1)
            for (f0, f1, _), (a, z) in zip(plays, p["logo_times"]):
                for frame, change in ((f0, round(a, 3)), (f1, round(z, 3))):
                    self.assertTrue((frame - 1) / FPS < change < max(frame / FPS, .001))


if __name__ == "__main__":
    unittest.main()
