"""Cleaning up an episode, on made-up files in a temporary folder. The Trash is a folder too."""
import contextlib, fcntl, io, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import finish, util
from studio.util import StudioError


class Finish(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.root = Path(t.name).resolve() / "studio"
        self.bin = self.root.parent / "trash"; self.bin.mkdir()
        def trash(cmd, **_):
            Path(cmd[-1]).rename(self.bin / Path(cmd[-1]).name)
        for m in (mock.patch.object(finish, "ROOT", self.root), mock.patch.object(util, "ROOT", self.root),
                  mock.patch.object(finish, "run", trash), mock.patch.object(finish, "trash_tool", lambda: ["trash"]),
                  mock.patch.object(finish, "probe", lambda p: {"video": True, "duration": 9})):
            m.start(); self.addCleanup(m.stop)
        for f in ("originals/ep1.mp4", "originals/ep10.mp4", "originals/README.md", "work/ep1-0123abcd/transcript.json",
                  "work/ep10-0123abcd/transcript.json", "work/ep1-extra-0123abcd/transcript.json", "reels/README.md",
                  "brand/brand.yaml", "assets/clips/a.mp4", "references/r.mp4"):
            self.put(f)
        self.reel("ep1", "good")
        self.reel("ep10", "other")

    def put(self, name, text=None, age=0):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text or name)
        t = 1_700_000_000 - age
        os.utime(p, (t, t))
        return p

    def reel(self, ep, name, final=True):
        d = f"reels/{ep}/{name}"
        for f in ("preview.mp4", "scenes/a.js", "versions/v001.yaml"):
            self.put(f"{d}/{f}", age=100)
        self.put(f"{d}/reel.yaml", f"video: {self.root}/originals/{ep}.mp4", age=100)
        if final:
            for f in (f"{ep}_{name}_1080x1920.mp4", "cover.jpg", "captions.srt"):
                self.put(f"{d}/{f}")

    def tree(self):
        return {str(p.relative_to(self.root)): p.read_text() for p in self.root.rglob("*") if p.is_file() and p.name != "busy.lock"}

    def go(self, ref="ep1", **k):
        with contextlib.redirect_stdout(io.StringIO()) as o:
            finish.finish(ref, **k)
        return o.getvalue()

    def refused(self, why, ref="ep1", **k):
        before = self.tree()
        with self.assertRaisesRegex(StudioError, why):
            self.go(ref, **k)
        self.assertEqual(self.tree(), before)
        self.assertEqual(list(self.bin.iterdir()), [])

    def code(self, ref="ep1"):
        return finish.look(ref)["code"]

    def test_list_changes_nothing(self):
        before = self.tree()
        self.assertIn("Nothing has been changed", self.go())
        self.assertEqual(self.tree(), before)

    def test_keeps_finals_and_leaves_everything_else_alone(self):
        before = self.tree()
        self.go(code=self.code())
        want = {k: v for k, v in before.items() if not k.startswith(("reels/ep1/", "work/ep1-0123abcd/")) and k != "originals/ep1.mp4"}
        for new, old in ((".mp4", "ep1_good_1080x1920.mp4"), (".jpg", "cover.jpg"), (".srt", "captions.srt")):
            want[f"finished/ep1/ep1_good{new}"] = f"reels/ep1/good/{old}"
        self.assertEqual(self.tree(), want)
        self.assertEqual({p.name for p in self.bin.iterdir()}, {"ep1.mp4", "ep1", "ep1-0123abcd"})

    def test_reel_without_a_final_needs_a_second_yes(self):
        self.reel("ep1", "draft", final=False)
        self.assertIn("would be lost", self.go())
        self.refused("No final version yet: draft", code=self.code())
        self.go(code=self.code(), drop=True)
        self.assertEqual(len(list((self.root / "finished/ep1").iterdir())), 3)

    def test_refuses_if_anything_changed_since_the_list(self):
        c = self.code()
        self.put("reels/ep1/good/reel.yaml", "video: x")
        self.refused("changed since", code=c)
        self.refused("changed since", code="yes")

    def test_warnings(self):
        self.put("reels/ep1/good/reel.yaml", "type: clean", age=-100)
        self.put("reels/ep1/good/notes.txt")
        out = self.go()
        self.assertIn("may be out of date", out)
        self.assertIn("notes.txt", out)

    def test_only_exact_names(self):
        self.refused("no episode called 'ep'", ref="ep")
        self.refused("no episode called '..'", ref="..")
        self.assertEqual(finish.look("originals/ep1.mp4")["key"], "ep1")

    def test_damaged_final(self):
        with mock.patch.object(finish, "probe", side_effect=StudioError("bad")):
            self.refused("damaged", code="x")

    def test_bad_copy_removes_nothing(self):
        with mock.patch.object(finish.filecmp, "cmp", return_value=False):
            self.refused("did not copy correctly", code=self.code())

    def test_waits_for_another_session(self):
        lock = self.put("work/ep1-0123abcd/busy.lock")
        c = self.code()
        with open(lock, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            self.refused("Another session", code=c)

    def test_earlier_finished_reel_is_not_overwritten(self):
        old = self.put("finished/ep1/ep1_good.mp4", "earlier")
        self.go(code=self.code())
        self.assertEqual(old.read_text(), "earlier")
        self.assertTrue((self.root / "finished/ep1/ep1_good-2.mp4").exists())

    def test_trash_problem_keeps_the_original_and_can_be_repeated(self):
        real = finish.run
        def stuck(cmd, **k):
            if Path(cmd[-1]).name == "ep1":
                raise StudioError("trash failed")
            real(cmd, **k)
        with mock.patch.object(finish, "run", stuck), self.assertRaisesRegex(StudioError, "are safe in finished/ep1"):
            self.go(code=self.code())
        self.assertTrue((self.root / "originals/ep1.mp4").exists())
        self.go(code=self.code())
        self.assertFalse((self.root / "originals/ep1.mp4").exists())
        self.assertEqual(len(list((self.root / "finished/ep1").iterdir())), 3)

    def test_video_outside_originals_is_not_touched(self):
        far = self.root.parent / "far.mp4"; far.write_text("x")
        self.put("reels/ep1/good/reel.yaml", f"video: {far}", age=100)
        self.assertIn("far.mp4", self.go())
        self.go(code=self.code())
        self.assertTrue(far.exists())


if __name__ == "__main__":
    unittest.main()
