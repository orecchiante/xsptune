"""`xsptune sets design|convert` produce sets the app accepts (needs lame and ffmpeg)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from xsptune import tonesets  # noqa: E402

PACKAGE = Path(tonesets.__file__).resolve().parents[1]            # the tested copy: source tree or installed
TOOL = [sys.executable, "-m", "xsptune", "sets"]
ENV = {**os.environ, "PYTHONPATH": str(PACKAGE.parent), "XSPTUNE_LANG": "en"}


@unittest.skipUnless(shutil.which("lame") and shutil.which("ffmpeg"), "needs lame and ffmpeg")
class ToneSetTool(unittest.TestCase):
    def read(self, folder: Path) -> dict:
        return {p.name: p.read_bytes() for p in folder.iterdir()}

    def test_design_example_recipe(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "arcade")
            env = {**ENV, "XSPTUNE_SETS": str(Path(tmp, "Sets"))}
            subprocess.run([*TOOL, "design", str(PACKAGE / "tonesets" / "example-arcade.json")],
                           check=True, capture_output=True, env=env)
            out = Path(tmp, "Sets", "arcade")                 # the sets folder by default
            manifest, found = tonesets.validate(tonesets.read_source(out))
            self.assertEqual((manifest["name"], len(found)), ("Arcade", 11))
            self.assertTrue(Path(out, "preview", "all.wav").is_file())

    def test_design_rejects_bad_recipe(self):
        with tempfile.TemporaryDirectory() as tmp:
            recipe = Path(tmp, "r.json")
            recipe.write_text(json.dumps({"format": 1, "name": "x", "tones": {"du": {"notes": [[0, "C1", 1, 0.2]]}}}))
            r = subprocess.run([*TOOL, "design", str(recipe), "--out", str(Path(tmp, "o"))], capture_output=True,
                               text=True, env=ENV)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("100 Hz", r.stderr)

    def test_convert_cuts_long_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp, "long.wav")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=880:duration=5",
                            "-ac", "2", "-ar", "44100", str(wav)], check=True)
            out = Path(tmp, "set")
            r = subprocess.run([*TOOL, "convert", "--out", str(out), "--name", "Test", f"du={wav}"],
                               check=True, capture_output=True, text=True, env=ENV)
            self.assertIn("cut from", r.stdout)
            _m, found = tonesets.validate(tonesets.read_source(out))
            self.assertEqual(list(found), ["du.mp3"])


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class Decode(unittest.TestCase):
    def test_decoded_audio_is_bounded(self):
        from xsptune import setmaker
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp, "long.wav")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=60",
                            "-ar", "16000", "-ac", "1", str(wav)], check=True)
            samples = setmaker.decode(wav, seconds=2.0)
            self.assertLessEqual(len(samples), 2 * setmaker.RATE)
            self.assertGreater(len(samples), 1.5 * setmaker.RATE)

    def test_only_local_regular_files(self):
        from xsptune import setmaker
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ("http://example.com/a.mp3", Path(tmp, "missing.wav"), Path(tmp)):
                with self.assertRaises(setmaker.SetMakerError):
                    setmaker.local_audio(bad)
            # a playlist pointing to the network is not followed (only the file protocol is allowed)
            playlist = Path(tmp, "list.m3u8")
            playlist.write_text("#EXTM3U\n#EXTINF:1,\nhttp://127.0.0.1:9/a.wav\n")
            with self.assertRaises(subprocess.CalledProcessError):
                setmaker.decode(playlist, seconds=1.0)

    def test_input_size_limit(self):
        from unittest import mock

        from xsptune import setmaker
        with tempfile.NamedTemporaryFile(suffix=".wav") as f, mock.patch.object(setmaker, "MAX_INPUT", 10):
            f.write(b"x" * 11)
            f.flush()
            with self.assertRaises(setmaker.SetMakerError):
                setmaker.local_audio(f.name)


if __name__ == "__main__":
    unittest.main()
