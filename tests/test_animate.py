"""Reels made from a script alone. No model, network or render needed."""
import contextlib, io, json, shutil, subprocess, sys, tempfile, unittest, wave
from pathlib import Path
from unittest import mock
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import animate, compose, finish, make, reel, sound, voice
from studio.util import *

SCENE = '<svg viewBox="0 0 1080 1920"><text id="w">{0}</text></svg><script>const draw = (t, c) => {{ $("#w").textContent = "{0}"; }};</script>'


def tones(path, plan, sr=48000):
    """A stand-in for speech: (seconds, loud or not)."""
    x = np.concatenate([np.sin(np.arange(int(s * sr)) * .03) * (.3 if on else .0005) for s, on in plan])
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, sr, 0, "NONE", "")); f.writeframes((x * 32000).astype("<i2").tobytes())


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(dir=ROOT / "work"); self.addCleanup(t.cleanup)
        self.d = Path(t.name) / "animated" / "demo"
        (self.d / "scenes").mkdir(parents=True); (self.d / "versions").mkdir()
        self.said = io.StringIO()
        for c in (contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(self.said)):
            c.__enter__(); self.addCleanup(c.__exit__, None, None, None)

    def spec(self, voice="none", lines=(("l1", "one two three four"), ("l2", "five", 3)), **k):
        ls = [{"id": x[0], "text": x[1]} | ({"hold": x[2]} if len(x) > 2 else {}) for x in lines]
        return {"type": "collage", "language": "en", "voice": {"from": voice}, "captions": {"show": True}, "end_card": False,
                "progress_bar": False, "lines": ls, "scenes": [{"file": "s.html", "lines": [x["id"] for x in ls]}]} | k

    def save(self, spec, scene=None):
        save_yaml(self.d / "reel.yaml", spec)
        for s in spec["scenes"]:
            (self.d / "scenes" / s["file"]).write_text(scene or SCENE.format(" ".join(x.get("text", "") for x in spec["lines"])))
        return self.d

    def bad(self, spec, says, scene=None, fn=animate.plan):
        with self.assertRaisesRegex(StudioError, says):
            fn(self.save(spec, scene))


class Timing(Base):
    def test_reading_time(self):
        self.assertAlmostEqual(animate.reading_time("one two three four", "en"), 1.7)
        self.assertGreater(animate.reading_time("ഒന്ന് രണ്ട് മൂന്ന് നാല്", "ml"), 1.7)

    def test_silent_lines_follow_each_other(self):
        t = animate.timeline(self.spec(), {})
        self.assertAlmostEqual(t[1]["a"], t[0]["b"])
        self.assertAlmostEqual(t[1]["b"] - t[1]["a"], 3)
        for x in t:
            self.assertAlmostEqual(x["b"] * FPS, round(x["b"] * FPS), 6)

    def test_spoken_length_wins(self):
        t = animate.timeline(self.spec(voice="recording", lines=[("l1", "hello")]), {"l1": 2.4})
        self.assertGreaterEqual(t[0]["b"] - t[0]["a"], 2.4)

    def test_mistakes(self):
        two = [{"file": "s.html", "lines": ["l2", "l1"]}]
        for change, says in (({"type": "cartoon"}, "type"), ({"language": "ta"}, "language"), ({"voice": "robot"}, "voice"),
                             ({"voice": "kokoro", "language": "ml"}, "Kokoro"), ({"lines": []}, "lines"),
                             ({"lines": [{"id": "a", "text": "x"}] * 2}, "used twice"), ({"lines": [{"id": "l1"}]}, "text"),
                             ({"scenes": [{"file": "s.html", "lines": ["l1", "nope"]}]}, "nope"), ({"scenes": two}, "order"),
                             ({"scenes": [{"file": "s.html", "lines": ["l1"]}]}, "l2")):
            self.bad(self.spec() | change, says, fn=animate.load)

    def test_new_reel(self):
        f = self.d.parent / "my words.txt"
        f.write_text("# a note to myself\nEverything has\nan undo button.\n\nBut you can't.\n#ItsTime\n")
        with mock.patch.object(animate, "ROOT", self.d.parent):
            d = animate.new(f, "Undo", "collage", "en", "none")
            with self.assertRaisesRegex(StudioError, "already exists"):
                animate.new(f, "undo", "collage", "en", "none")
        s = load_yaml(d / "reel.yaml")
        self.assertEqual([x["text"] for x in s["lines"]], ["Everything has", "an undo button.", "But you can't.", "#ItsTime"])
        self.assertEqual([x["lines"] for x in s["scenes"]], [["l1", "l2"], ["l3", "l4"]])
        self.assertFalse(s["captions"]["show"])                # collage shows its words on paper


class Cues(Base):
    def cue(self, c, **k):
        s = self.spec(**k); s["scenes"][0]["cues"] = {"x": c}
        return s

    def test_cue_follows_its_line(self):
        p = animate.plan(self.save(self.cue({"line": "l2", "shift": .4, "sound": "pop"})))
        a = p["lines"][1]["a"]
        self.assertAlmostEqual(p["scenes"][0]["cues"]["x"], a + .4, 2)
        self.assertAlmostEqual(p["scenes"][0]["cues"]["l2"], a, 2)     # every line is a cue without asking
        self.assertEqual([(round(h["t"], 2), h["name"]) for h in p["hits"]], [(round(a + .4, 2), "pop")])

    def test_cue_on_a_word(self):
        p = animate.plan(self.save(self.cue({"line": "l1", "word": "three"})))
        self.assertTrue(.3 < p["scenes"][0]["cues"]["x"] < 1.5)
        self.bad(self.cue({"line": "l1", "word": "nine"}), "nine")

    def test_mistakes(self):
        self.bad(self.cue({"line": "l2", "shift": 9}), "outside")
        self.bad(self.cue({"line": "zz"}), "zz")
        self.bad(self.cue({"line": "l1", "sound": "boom.mp3"}), "boom.mp3")

    def test_scenes_that_depend_on_more_than_time_are_refused(self):
        for bad in ("Math.random()", "setTimeout(f, 1)", "fetch('x')", "new Image().src = 'https://x.com/a.png'", "Date.now()", "requestAnimationFrame(f)"):
            self.bad(self.spec(), "scene|time|internet", f"<svg></svg><script>const draw = t => {{ {bad} }}</script>")
        self.bad(self.spec(), "transition|animation", "<style>a{transition: all 1s}</style><script>const draw = t => {}</script>")
        self.bad(self.spec(), "script", "<svg></svg>")
        for fine in ("Save the Date", "We import rice", "An animation: ours"):  # ordinary words on a scene
            animate.plan(self.save(self.spec(), f"<svg></svg><script>const s = '{fine}'; const draw = t => {{}}</script>"))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_scene_is_tried_out_first(self):
        self.bad(self.spec(), "typo", "<svg></svg><script>const draw = (t, c, d) => { d.cl(typo) }</script>")
        self.bad(self.spec(), "ghost", "<svg></svg><script>const draw = (t, c, d) => { d.P(t, c.ghost, 1) }</script>")

    def test_missing_script_words_are_pointed_out(self):
        s = self.spec(captions={"show": False})
        animate.plan(self.save(s, SCENE.format("one two three")))
        self.assertIn("four", self.said.getvalue())

    def test_pictures_must_be_there(self):
        self.bad(self.spec(), "cat.png", '<svg><image href="pictures/cat.png"/></svg><script>const draw = t => {}</script>')


class Voices(Base):
    lines = [{"id": f"l{i}", "text": f"line {i}"} for i in (1, 2, 3)]

    def rec(self, n):
        f = self.d / "rec.wav"
        tones(f, [(.4, 0)] + [(.8, 1), (.7, 0)] * n)
        return f

    def test_pauses_split_a_recording(self):
        got = voice.take(self.d, self.rec(3), self.lines, "ml")
        self.assertEqual(sorted(got), ["l1", "l2", "l3"])
        for v in got.values():
            self.assertAlmostEqual(v, .96, 1)
        self.assertEqual(voice.lengths(self.d, self.lines), got)

    def test_wrong_number_of_pauses_stops(self):
        with self.assertRaisesRegex(StudioError, r"(?s)2 .*3 .*0:00.4"):
            voice.take(self.d, self.rec(2), self.lines, "ml")
        self.assertFalse((self.d / "voice").exists())

    def test_one_file_per_line(self):
        src = self.d / "takes"; src.mkdir()
        for i in (1, 2):
            tones(src / f"l{i}.wav", [(.3, 0), (1, 1), (.3, 0)])
        with self.assertRaisesRegex(StudioError, "l3"):
            voice.take(self.d, src, self.lines, "ml")
        tones(src / "l3.wav", [(1, 1)])
        (src / "l1.json").write_text(json.dumps([{"text": "line", "type": "word", "start": .3, "end": .7}, {"text": " ", "type": "spacing", "start": .7, "end": .7},
                                                 {"text": "1", "type": "word", "start": .8, "end": 1.3}]))
        voice.take(self.d, src, self.lines, "ml")
        w = voice.words(self.d, self.lines[0])                   # times move with the trimmed silence
        self.assertEqual([x["w"] for x in w], ["line", "1"])
        self.assertAlmostEqual(w[0]["a"], .08, 1)
        self.assertIsNone(voice.words(self.d, self.lines[1]))

    def test_heard_words_stay_inside_the_recording(self):
        w = voice.fit([{"w": "an", "a": .08, "b": .46}, {"w": "undo", "a": .46, "b": 1.11}, {"w": "button.", "a": 1.11, "b": 2.0}], 1.1)
        self.assertLess(w[2]["a"], .7); self.assertLessEqual(w[2]["b"], 1.1); self.assertAlmostEqual(w[0]["a"], .08)
        good = [{"w": "an", "a": .08, "b": .3}]
        self.assertEqual(voice.fit(good, 1.1), good)

    def test_changed_line_needs_its_voice_again(self):
        s = self.spec(voice="recording", lines=[("l1", "line 1"), ("l2", "line 2"), ("l3", "line 3")], language="ml")
        self.bad(s, "voice")
        voice.take(self.d, self.rec(3), self.lines, "ml")
        self.assertTrue(animate.plan(self.d)["voice"])
        s["lines"][1]["text"] = "line two"
        self.bad(s, "l2")
        src = self.d / "takes"; src.mkdir()
        tones(src / "l2.wav", [(2, 1)])                           # only the changed line is made again
        self.assertGreater(voice.take(self.d, src, s["lines"], "ml")["l2"], 1.9)
        animate.plan(self.d)

    def test_storyboard_can_come_before_the_voice(self):
        self.assertGreater(animate.plan(self.save(self.spec(voice="elevenlabs")), draft=True)["speech"], 2)


class Page(Base):
    def page(self, p):
        b = self.d / "build"; b.mkdir(exist_ok=True)
        compose.build(p, [], b)
        return (b / "index.html").read_text()

    def test_no_video_and_one_layer_per_scene(self):
        h = self.page(animate.plan(self.save(self.spec())))
        self.assertNotIn('<video id="base"', h)
        self.assertEqual(h.count('class="sc"'), 1)

    def test_end_card_never_mentions_an_episode(self):
        s = self.spec(end_card=True); del s["progress_bar"]
        h = self.page(animate.plan(self.save(s)))
        self.assertNotIn("full episode", h)
        self.assertNotIn('id="bar"', h)

    def test_malayalam_line_without_word_times_stays_whole(self):
        text = "ഇരുട്ടിനെ പഴിക്കുന്നതിനു പകരം ഒരു ചെറിയ വിളക്ക് കൊളുത്തൂ"
        s = self.spec(voice="recording", lines=[("l1", text)], language="ml")
        self.save(s)
        tones(self.d / "r.wav", [(2, 1)]); voice.take(self.d, self.d / "r.wav", s["lines"], "ml")
        p = animate.plan(self.d)
        self.assertEqual(len(p["captions"]), 1)
        self.assertFalse(p["captions"][0]["hot"])
        h = self.page(p)
        self.assertIn("വിളക്ക്</span>", h)                       # whole words only
        self.assertNotIn('hot("#c', h)
        self.assertIn('class="cap two"', h)                       # fitted to the width by scene_kit.js: checked by eye

    def test_podcast_page_is_unchanged(self):
        ws = [{"w": w, "a": i * .4, "b": i * .4 + .3} for i, w in enumerate("one two three four".split())]
        p = {"spec": {"captions": {"show": True}, "end_card": False}, "brand": brand(), "words": ws, "anims": [], "speech": 2, "total": 2, "end_lines": [], "exact_words": True}
        h = self.page(p)
        self.assertIn('<video id="base"', h)
        self.assertNotIn("scene_kit", h)


class Sound(Base):
    def test_effects_alone_pass_the_checks(self):
        s = self.spec(); s["scenes"][0]["cues"] = {"x": {"at": 1.0, "sound": "pop"}}
        p = animate.plan(self.save(s))
        w = self.d / "mix.wav"; sound.mix(p, None, w)
        x = voice.read(w)
        self.assertLess(abs(x[:int(.95 * 48000)]).max(), .001)
        self.assertGreater(abs(x[int(.98 * 48000):int(1.1 * 48000)]).max(), .1)
        self.assertAlmostEqual(len(x) / 48000, p["total"], 2)
        v = self.d / "v.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=red:s=540x960:r=30:d={p['total']}", "-i", w, "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", v])
        self.assertEqual(make.check(v, p, [])[0], [])

    def test_own_effect_starts_on_its_moment(self):
        (self.d / "audio").mkdir()
        tones(self.d / "audio/rip.wav", [(.7, 0), (.5, 1)])       # ElevenLabs files often start with silence
        s = self.spec(); s["scenes"][0]["cues"] = {"x": {"at": 1.0, "sound": "rip.wav"}}
        p = animate.plan(self.save(s))
        self.assertIn("rip.wav", self.said.getvalue())             # no source written down
        w = self.d / "mix.wav"; sound.mix(p, None, w)
        x = voice.read(w)
        self.assertGreater(abs(x[int(1.02 * 48000):int(1.1 * 48000)]).max(), .1)

    def test_voice_lands_on_its_line(self):
        s = self.spec(voice="recording", lines=[("l1", "line 1"), ("l2", "line 2")], language="ml"); s["lines"][0]["hold"] = 2
        self.save(s)
        tones(self.d / "r.wav", [(.5, 1), (.6, 0), (.5, 1)]); voice.take(self.d, self.d / "r.wav", s["lines"], "ml")
        p = animate.plan(self.d)
        x = voice.read(voice.track(self.d, p["lines"], p["total"], self.d / "t.wav"))
        self.assertLess(abs(x[int(1.2 * 48000):int(1.95 * 48000)]).max(), .01)
        self.assertGreater(abs(x[int(2.1 * 48000):int(2.4 * 48000)]).max(), .05)


class Safety(Base):
    def test_every_part_counts_as_a_change(self):
        s = self.spec(voice="recording", lines=[("l1", "line 1")], language="ml", music="song.wav", cast=["pal"]); s["scenes"][0]["cues"] = {"x": {"at": .2, "sound": "rip.wav"}}
        self.save(s)
        (self.d / "audio").mkdir(); cast = self.d / "cast"; cast.mkdir()
        for f in ("rip", "song"):
            tones(self.d / f"audio/{f}.wav", [(1, 1)])
        tones(self.d / "r.wav", [(1, 1)]); voice.take(self.d, self.d / "r.wav", s["lines"], "ml")
        (cast / "pal.js").write_text("const draw = () => '';")
        with mock.patch.object(animate, "CAST", [cast]):
            sig = lambda: reel.signature(self.d, animate.plan(self.d))
            seen = [sig()]
            self.assertEqual(sig(), seen[0])
            for f in ("voice/l1.wav", "audio/rip.wav", "audio/song.wav", "scenes/s.html", "cast/pal.js"):
                p = self.d / f
                p.write_bytes(p.read_bytes() + b"\n\n")
                self.assertNotIn(sig(), seen, f); seen.append(sig())

    def test_undo_brings_back_scene_and_voice(self):
        self.save(self.spec()); v = self.d / "voice"; v.mkdir()
        (v / "l1.wav").write_text("old"); (v / "l2.wav").write_text("same"); (self.d / "scenes/s.html").write_text("A")
        reel.remember(self.d)
        (v / "l1.wav").write_text("new"); (self.d / "scenes/s.html").write_text("B"); (self.d / "audio").mkdir(); (self.d / "audio/x.mp3").write_text("x")
        reel.restore(self.d)
        self.assertEqual([(v / "l1.wav").read_text(), (self.d / "scenes/s.html").read_text()], ["old", "A"])
        self.assertFalse((self.d / "audio/x.mp3").exists())
        self.assertEqual(len(list((self.d / "versions/files").iterdir())), 4)   # "same" is stored once
        reel.restore(self.d, "2")
        self.assertEqual([(v / "l1.wav").read_text(), (self.d / "audio/x.mp3").read_text()], ["new", "x"])

    def test_finish_leaves_animated_reels_alone(self):
        base = self.d.parent.parent
        shutil.copytree(self.d.parent, base / "reels/animated")
        with mock.patch.object(finish, "ROOT", base):
            for ref in ("animated", "reels/animated/", "Animated"):
                with self.assertRaisesRegex(StudioError, "not an episode"):
                    finish.find_episode(ref)
        self.assertTrue((base / "reels/animated/demo").is_dir())


if __name__ == "__main__":
    unittest.main()
