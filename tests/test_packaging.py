"""Launchers and the Requirements check: nothing third-party is bundled, placeholders are filled, the
scripts stay executable, and each system gets official install commands only."""
import importlib.util
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "tools" / "build_launchers.py"
LAUNCHERS = ROOT / "packaging" / "launchers"
BASH = unittest.skipUnless(os.path.exists("/bin/bash"), "needs bash")
POSIX = unittest.skipIf(os.name == "nt", "POSIX file permissions (not used on Windows)")



@unittest.skipUnless(BUILD.exists() and LAUNCHERS.exists(), "source checkout only")
class Launchers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("build_launchers", BUILD)
        cls.build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.build)

    @BASH
    def test_shell_scripts_parse(self):
        for name in ("install.sh", "macos-launcher.sh", "linux-launcher.sh"):
            subprocess.run(["/bin/bash", "-n", str(LAUNCHERS / name)], check=True)

    def test_templates_are_filled(self):
        for name in ("install.sh", "macos-launcher.sh", "linux-launcher.sh", "XSPtune.cmd"):
            text = self.build.fill(name, "9.9.9", "x.whl", "ab" * 32).decode()
            for key in ("@SOURCE@", "@VERSION@", "@WHEEL@", "@WHEEL_SHA256@"):
                self.assertNotIn(key, text)
        sh = self.build.fill("install.sh", "9.9.9", "x.whl", "ab" * 32).decode()
        self.assertIn('WHEEL="$here/x.whl"', sh)
        self.assertIn('WHEEL_SHA256="' + "ab" * 32 + '"', sh)
        self.assertIn('SOURCE="${XSPTUNE_SOURCE:-$WHEEL[gui]}"', sh)
        self.assertNotIn("https://github.com", sh)                    # no download of XSPtune itself
        cmd = self.build.fill("XSPtune.cmd", "9.9.9", "x.whl", "ab" * 32, crlf=True)
        self.assertIn(b'set "WHEEL=%~dp0x.whl"', cmd)
        self.assertIn(b"ab" * 32, cmd)
        self.assertNotIn(b"\r\r", cmd)
        self.assertEqual(cmd.count(b"\n"), cmd.count(b"\r\n"))

    def test_archives(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(self.build.subprocess, "run", self._fake_wheel):
            files = {f.name: f for f in self.build.build(Path(tmp))}
            ver = self.build.version()
            with zipfile.ZipFile(files[f"XSPtune-{ver}-macOS.zip"]) as z:
                modes = {i.filename: (i.external_attr >> 16) & 0o777 for i in z.infolist()}
                self.assertEqual(modes["XSPtune.app/Contents/MacOS/XSPtune"], 0o755)
                self.assertEqual(modes["XSPtune.app/Contents/Resources/install.sh"], 0o755)
                self.assertIn(b"<string>XSPtune</string>", z.read("XSPtune.app/Contents/Info.plist"))
                wheel = f"XSPtune.app/Contents/Resources/xsptune-{ver}-py3-none-any.whl"
                self.assertEqual(z.read(wheel), b"wheel")                                 # carries XSPtune
                sha = __import__("hashlib").sha256(b"wheel").hexdigest()
                self.assertIn(sha.encode(), z.read("XSPtune.app/Contents/Resources/install.sh"))
                self.assertLess(sum(i.file_size for i in z.infolist()), 512 * 1024)   # no bundled runtime
            with tarfile.open(files[f"XSPtune-{ver}-Linux.tar.gz"]) as t:
                self.assertEqual(t.getmember("xsptune/xsptune-launcher.sh").mode, 0o755)
                self.assertIn(f"xsptune/xsptune-{ver}-py3-none-any.whl", t.getnames())
            with zipfile.ZipFile(files[f"XSPtune-{ver}-Windows.zip"]) as z:
                self.assertEqual(sorted(z.namelist()), sorted(["XSPtune/XSPtune.cmd", "XSPtune/xsptune.ico",
                                                               f"XSPtune/xsptune-{ver}-py3-none-any.whl"]))
            sums = files["SHA256SUMS"].read_text()
            self.assertEqual(len(sums.splitlines()), 4)

    def test_windows_exe_is_added_and_checked(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(self.build.subprocess, "run", self._fake_wheel):
            exe = Path(tmp) / "XSPtune.exe"
            exe.write_bytes(b"MZ" + b"\0" * 64)
            files = {f.name: f for f in self.build.build(Path(tmp) / "out", windows_exe=exe)}
            with zipfile.ZipFile(files[f"XSPtune-{self.build.version()}-Windows.zip"]) as z:
                self.assertIn("XSPtune/XSPtune.exe", z.namelist())
                self.assertIn("XSPtune/XSPtune.cmd", z.namelist())
            exe.write_bytes(b"#!/bin/sh\n")
            with self.assertRaises(SystemExit):
                self.build.build(Path(tmp) / "out2", windows_exe=exe)

    def _fake_wheel(self, argv, check):
        out = Path(argv[argv.index("-w") + 1])
        (out / f"xsptune-{self.build.version()}-py3-none-any.whl").write_bytes(b"wheel")


class Requirements(unittest.TestCase):
    def setUp(self):
        from xsptune import i18n, requirements
        self.requirements = requirements
        p = mock.patch.dict(os.environ, {"XSPTUNE_LANG": "en"})
        p.start()
        self.addCleanup(p.stop)
        i18n.reload()

    def check(self, platform, libusb=True, which=lambda name, path=None: None, brew=None, helper=True):
        from xsptune import privileged

        def find_python():
            if not helper:
                raise privileged.HelperUnavailable("no tools")
            return "/usr/bin/python3"
        with mock.patch.object(self.requirements.sys, "platform", platform), \
                mock.patch.object(self.requirements, "_libusb_ok", lambda: libusb), \
                mock.patch.object(self.requirements.shutil, "which", which), \
                mock.patch.object(self.requirements, "brew", lambda: brew), \
                mock.patch.object(privileged, "find_python", find_python):
            return {r.key: r for r in self.requirements.check()}

    def test_macos_without_homebrew_offers_homebrew_first(self):
        reqs = self.check("darwin", libusb=False, helper=False)
        self.assertEqual(list(reqs)[:3], ["homebrew", "libusb", "clt"])
        self.assertIn("raw.githubusercontent.com/Homebrew/install", reqs["homebrew"].command)
        self.assertIsNone(reqs["libusb"].command)
        self.assertEqual(reqs["clt"].command, "xcode-select --install")
        self.assertEqual({r.key for r in self.requirements.missing_required(list(reqs.values()))},
                         {"homebrew", "libusb", "clt"})

    def test_macos_with_homebrew(self):
        reqs = self.check("darwin", libusb=False, brew="/opt/homebrew/bin/brew")
        self.assertNotIn("homebrew", reqs)
        self.assertEqual(reqs["libusb"].command, "/opt/homebrew/bin/brew install libusb")
        self.assertEqual(reqs["audio_tools"].command, "/opt/homebrew/bin/brew install ffmpeg lame")
        self.assertFalse(reqs["audio_tools"].required)

    def test_linux_uses_the_package_manager_found(self):
        which = lambda name, path=None: "/usr/bin/dnf" if name == "dnf" else None  # noqa: E731
        reqs = self.check("linux", libusb=False, which=which)
        self.assertEqual(reqs["libusb"].command, "sudo dnf install -y libusb1")
        self.assertFalse(reqs["usb_permission"].ok)
        self.assertEqual(reqs["usb_permission"].command, "sudo dnf install -y polkit")

    def test_windows_links_to_official_pages_only(self):
        reqs = self.check("win32", libusb=False)
        self.assertIsNone(reqs["winusb"].ok)
        self.assertIn("zadig", reqs["winusb"].url)
        self.assertTrue(all(r.command is None for r in reqs.values()))

    @BASH
    def test_terminal_script_shows_the_command_and_waits(self):
        text = self.requirements.terminal_script("brew install libusb", "Runs:", "Done")
        self.assertIn("brew install libusb", text)
        self.assertTrue(text.rstrip().endswith("read -r _"))
        subprocess.run(["/bin/bash", "-n"], input=text.encode(), check=True)

    @POSIX
    def test_run_in_terminal_on_macos_opens_terminal(self):
        calls = []
        with mock.patch.object(self.requirements.sys, "platform", "darwin"), \
                mock.patch.object(self.requirements.subprocess, "Popen", lambda argv, **k: calls.append(argv)):
            self.assertTrue(self.requirements.run_in_terminal("xcode-select --install"))
        argv = calls[0]
        self.assertEqual(argv[:3], [self.requirements.OPEN, "-a", "Terminal"])
        script = Path(argv[3])
        self.assertIn("xcode-select --install", script.read_text())
        self.assertEqual(script.stat().st_mode & 0o777, 0o700)
        __import__("shutil").rmtree(script.parent)


if __name__ == "__main__":
    unittest.main()


class Uninstall(unittest.TestCase):
    def setUp(self):
        from xsptune import i18n, uninstall
        self.u = uninstall
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, self.tmp, True)
        p = mock.patch.dict(os.environ, {"XSPTUNE_LANG": "en", "XSPTUNE_HOME": str(self.tmp / ".xsptune")})
        p.start()
        self.addCleanup(p.stop)
        i18n.reload()

    def test_data_folder_is_offered_only_when_it_is_xsptunes(self):
        self.assertIsNone(self.u.data_folder())                       # does not exist yet
        (self.tmp / ".xsptune").mkdir()
        self.assertEqual(self.u.data_folder(), (self.tmp / ".xsptune").resolve())
        other = self.tmp / "my-files"
        other.mkdir()
        with mock.patch.dict(os.environ, {"XSPTUNE_HOME": str(other)}):
            self.assertIsNone(self.u.data_folder())                   # not named .xsptune and no lock file
            (other / ".lock").write_text("")
            self.assertEqual(self.u.data_folder(), other.resolve())
        for dangerous in (str(Path.home()), "/"):
            with mock.patch.dict(os.environ, {"XSPTUNE_HOME": dangerous}):
                self.assertIsNone(self.u.data_folder())

    def test_mac_app_must_be_xsptunes_bundle(self):
        app = self.tmp / "XSPtune.app"
        with mock.patch.dict(os.environ, {"XSPTUNE_APP": str(app)}):
            self.assertIsNone(self.u.mac_app())
            (app / "Contents" / "MacOS").mkdir(parents=True)
            (app / "Contents" / "MacOS" / "XSPtune").write_text("#!/bin/bash\n")
            self.assertEqual(self.u.mac_app(), app)
        with mock.patch.dict(os.environ, {"XSPTUNE_APP": str(self.tmp)}):
            self.assertIsNone(self.u.mac_app())

    @BASH
    def test_posix_script(self):
        (self.tmp / ".xsptune").mkdir()
        with mock.patch.object(self.u.sys, "platform", "linux"), mock.patch.object(self.u, "uv", lambda: "/u/uv"):
            text = self.u.script(4242)
        subprocess.run(["/bin/bash", "-n"], input=text.encode(), check=True)
        self.assertIn("kill -0 4242", text)
        self.assertIn("/u/uv tool uninstall xsptune", text)
        self.assertIn("xsptune.desktop", text)
        self.assertIn(str((self.tmp / ".xsptune").resolve()), text)
        self.assertLess(text.index("tool uninstall"), text.index("rm -rf"))   # data only after, and asked
        self.assertIn('case "$answer" in y|Y)', text)

    def test_no_data_question_without_a_valid_folder(self):
        with mock.patch.object(self.u.sys, "platform", "linux"):
            self.assertNotIn("rm -rf", self.u.script(1))

    def test_windows_script(self):
        (self.tmp / ".xsptune").mkdir()
        with mock.patch.object(self.u.sys, "platform", "win32"), mock.patch.object(self.u, "uv", lambda: r"C:\u\uv.exe"):
            text = self.u.script(77)
        self.assertNotIn("\n", text.replace("\r\n", ""))
        self.assertIn('"C:\\u\\uv.exe" tool uninstall xsptune || goto fail', text)
        self.assertIn('PID eq 77', text)
        self.assertIn("XSPtune.lnk", text)
        self.assertIn(':fail', text)
