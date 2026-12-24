"""Fast checks that need no video, model or network."""
import contextlib, io, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import compose, prepare, reel, reframe
from studio.util import *


def words(text, step=.4):
    return [{"w": w, "a": round(i * step, 2), "b": round(i * step + .3, 2)} for i, w in enumerate(text.split())]


class Times(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(parse_time("1:30"), 90)
        self.assertEqual(parse_time("1:30:00"), 5400)
        self.assertEqual(parse_range("12:30-13:15"), (750, 795))
        self.assertEqual(parse_range("12:30 to 13:15"), (750, 795))

    def test_mistakes(self):
        for bad in ("13:15-12:30", "12:75-13:00", "soon", "12:30"):
            with self.assertRaises(StudioError):
                parse_range(bad)


class Cutting(unittest.TestCase):
    tr = {"words": [{"w": "One", "a": 0, "b": .4}, {"w": "um,", "a": .5, "b": .9}, {"w": "two.", "a": 1, "b": 1.4},
                    {"w": "Three.", "a": 4, "b": 4.5}], "silences": [[1.4, 4]], "exact_words": True}

    def spec(self, **k):
        return {"segments": [{"from": 0, "to": 4.6}], "trim_pauses": .7, "remove_fillers": True} | k

    def test_pause_and_filler_removed(self):
        k = reel.keep_ranges(self.spec(), self.tr)
        self.assertLess(sum(b - a for a, b in k), 2.3)
        self.assertIsNone(reel.to_output(.7, k))
        self.assertIsNone(reel.to_output(2.5, k))

    def test_laughter_kept(self):                       # a gap between words that is not silent
        k = reel.keep_ranges(self.spec(remove_fillers=False), self.tr | {"silences": []})
        self.assertAlmostEqual(sum(b - a for a, b in k), 4.6, 1)

    def test_whole_frames(self):
        for a, b in reel.keep_ranges(self.spec(), self.tr):
            self.assertAlmostEqual((b - a) * FPS, round((b - a) * FPS), 6)

    def test_snaps_to_sentences(self):
        ws = words("This is one. Here is the second one. And a third.")
        self.assertEqual(reel.snap(ws, 1.5, 3.0), (1.2, 3.1))


class Finding(unittest.TestCase):
    ws = words("The plan is simple, but the plan changes by 40%.")

    def test_locate(self):
        self.assertEqual(reel.locate("the plan", self.ws), 0)
        self.assertEqual(reel.locate("the plan", self.ws, 2), 2.0)
        self.assertEqual(reel.locate("40%", self.ws), 3.6)

    def test_not_said(self):
        with self.assertRaisesRegex(StudioError, "simple"):
            reel.locate("simply", self.ws)

    def test_looping_transcript_cleaned(self):
        out = prepare.clean(words("yes yes yes yes yes [MUSIC] , done"))
        self.assertEqual([w["w"] for w in out], ["yes", "yes", "yes,", "done"])


class Versions(unittest.TestCase):
    def test_undo(self):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
            d = Path(t)
            (d / "versions").mkdir()
            (d / "reel.yaml").write_text("a: 1")
            reel.remember(d)
            (d / "reel.yaml").write_text("a: 2")
            reel.restore(d)
            self.assertEqual((d / "reel.yaml").read_text(), "a: 1")
            reel.restore(d, "2")
            self.assertEqual((d / "reel.yaml").read_text(), "a: 2")


class Framing(unittest.TestCase):
    def test_window_stays_inside(self):
        for x in (0, 900, 1800):
            a, b, w, h = reframe.window([x, 300, 100, 100], 1920, 1080, W / H)
            self.assertTrue(0 <= a <= 1920 - w + .01 and 0 <= b <= 1080 - h + .01)
            self.assertAlmostEqual(w / h, W / H, 3)

    def test_two_people_found(self):
        f = {i: [(100, 80, 60, 60), (450, 80, 60, 60)] for i in range(0, 60, 5)}
        self.assertEqual(len(reframe.people(f, 0, 60)), 2)

    def test_captions_avoid_face(self):
        spans = [{"f0": 0, "f1": 90, "faces": [[300, 1300, 400, 400]]}]
        self.assertNotEqual(compose.place([1390, 890], 180, 0, 2, spans, []), 1390)

    def test_paths_cannot_escape(self):
        with self.assertRaises(StudioError):
            inside(ROOT / "assets/clips", "../../../etc/passwd")


if __name__ == "__main__":
    unittest.main()
