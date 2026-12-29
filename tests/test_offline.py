"""Run without a Muse account or any network access."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "muse-fashion" / "scripts"


class OfflineTest(unittest.TestCase):
    def test_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "对照"
            args = [sys.executable, str(SCRIPTS / "shot_review.py"),
                    "examples/mirror.mp4", str(output), "--result", "examples/street.mp4"]
            subprocess.run(args, cwd=ROOT, check=True)
            report = json.loads((output / "metrics.json").read_text("utf8"))
            for key, seconds in [("REF", 8), ("MUSE", 15)]:
                self.assertEqual(report[key]["duration_seconds"], seconds)
                self.assertEqual(len(report[key]["frame_times"]), seconds * 2)
                self.assertEqual(report[key]["audio_streams"], [])
                self.assertTrue((output / key / "last.jpg").is_file())
            self.assertTrue((output / "review_06.jpg").is_file())
            self.assertNotEqual(subprocess.run(args, cwd=ROOT, capture_output=True).returncode, 0)

    def test_direct_outfit_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "review"
            # Low fps leaves empty half-second bins in the comparison.
            sparse = Path(tmp) / "sparse.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-i", "examples/cafe.mp4",
                            "-vf", "fps=1,scale=180:320", "-t", "3", str(sparse)],
                           cwd=ROOT, check=True)
            subprocess.run([sys.executable, str(SCRIPTS / "shot_review.py"),
                            str(sparse), str(output), "--result", "examples/cafe.mp4"],
                           cwd=ROOT, check=True)
            report = json.loads((output / "metrics.json").read_text("utf8"))
            self.assertEqual(report["REF"]["frame_times"], [0, 1, 2])
            clip = report["MUSE"]
            self.assertEqual(clip["duration_seconds"], 8)
            self.assertEqual(clip["audio_streams"], [])
            self.assertEqual((clip["video"]["width"], clip["video"]["height"]), (720, 1280))
            self.assertTrue((output / "MUSE" / "t_0006.000.jpg").is_file())

    @unittest.skipUnless(sys.platform == "win32", "Windows local drafts")
    def test_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            def local(*args):
                return subprocess.check_output(
                    [sys.executable, "-X", "utf8", str(SCRIPTS / "muse.py"), *args],
                    cwd=ROOT, env=dict(os.environ, LOCALAPPDATA=tmp), encoding="utf8"
                ).strip()

            local("add", "演示店")
            number = local("draft", "演示店", "镜拍", "examples/look.jpg", "examples/mirror.txt")
            job = json.loads(local("show", number))
            self.assertEqual(job["status"], "草稿")
            self.assertEqual(job["account"], "演示店")
            self.assertEqual(job["link"], "")
            self.assertEqual(len(job["digest"]), 64)


if __name__ == "__main__":
    unittest.main()
