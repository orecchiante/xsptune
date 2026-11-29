"""The USB helper and its unprivileged side, without root and without hardware.

The privileged command itself cannot run here (it needs root); everything around it does: the message
format and its limits, the server against the fake loader, the installation checks, the install script
(run for real with the current user as owner), the socket ownership checks and cancel/connect coordination.
"""
import ast
import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

if sys.platform == "win32":
    raise unittest.SkipTest("the USB helper is used on macOS and Linux only")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))

import fixtures  # noqa: E402
from fake_loader import FakeLoader  # noqa: E402
from xsptune import operations, privileged, usbhelper  # noqa: E402
from xsptune.transport import uboot  # noqa: E402

SRC = Path(usbhelper.__file__).resolve().parents[1]               # the tested copy: source tree or installed
BLOB = b"L" * uboot.LOADER_SIZE
UID = os.getuid()


def fake_open(port):
    def open_loader(blob):
        if blob != BLOB:
            raise uboot.LoaderError("br28loader.bin does not match the reviewed version")
        return port
    return open_loader


class Pair:
    """A RemotePort talking to a usbhelper.Server in a thread over a socket pair."""

    def __init__(self, port, blob=BLOB):
        self.a, self.b = socket.socketpair()
        self.port = port
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.error = None
        self.thread.start()
        self.remote = privileged.RemotePort(self.a, blob)

    def _serve(self):
        try:
            usbhelper.Server(self.b, fake_open(self.port)).run()
        except Exception as exc:  # noqa: BLE001
            self.error = exc
        finally:
            self.b.close()

    def close(self):
        self.remote.close()
        self.thread.join(5)


class Messages(unittest.TestCase):
    def test_round_trip_and_limits(self):
        a, b = socket.socketpair()
        with a, b:
            sender = threading.Thread(target=usbhelper.send, args=(a, {"op": "read"}, b"x" * usbhelper.MAX_PAYLOAD))
            sender.start()
            header, payload = usbhelper.recv(b)
            sender.join(5)
            self.assertEqual((header, len(payload)), ({"op": "read"}, usbhelper.MAX_PAYLOAD))
            with self.assertRaises(usbhelper.HelperError):
                usbhelper.send(a, {}, b"x" * (usbhelper.MAX_PAYLOAD + 1))
            a.sendall((usbhelper.MAX_HEADER + 1).to_bytes(4, "big") + (0).to_bytes(4, "big"))
            with self.assertRaises(usbhelper.HelperError):
                usbhelper.recv(b)

    def test_rejects_non_object_header(self):
        a, b = socket.socketpair()
        with a, b:
            a.sendall((2).to_bytes(4, "big") + (0).to_bytes(4, "big") + b"[]")
            with self.assertRaises(usbhelper.HelperError):
                usbhelper.recv(b)

    def test_peer_uid_is_reported_by_the_kernel(self):
        a, b = socket.socketpair()
        with a, b:
            self.assertEqual(usbhelper.peer_uid(a), UID)


class Server(unittest.TestCase):
    def setUp(self):
        self.raw = fixtures.build()
        self.port = FakeLoader(self.raw, fixtures.CHIP_KEY)

    def test_remote_port_reads_and_writes(self):
        pair = Pair(self.port)
        try:
            r = pair.remote
            self.assertEqual((r.chip_key, r.flash_size), (fixtures.CHIP_KEY, len(self.raw)))
            seen = []
            self.assertEqual(r.read(0, len(self.raw), lambda d, t: seen.append(d)), self.raw)
            self.assertEqual(seen[-1], len(self.raw))
            r.allow_writes([0x10000])
            r.erase_sector(0x10000)
            r.write_sector(0x10000, b"\x00" * 0x1000)
            self.assertEqual(r.read(0x10000, 0x1000), b"\x00" * 0x1000)
            with self.assertRaises(uboot.Refused):            # the loader's filter still applies
                r.erase_sector(0x11000)
        finally:
            pair.close()
        self.assertIsNone(pair.error)
        self.assertTrue(self.port.closed)

    def test_wrong_loader_is_refused(self):
        with self.assertRaises(uboot.LoaderError):
            Pair(self.port, blob=b"x" * 100)

    def test_out_of_range_requests_end_the_session(self):
        for header, payload in ({"op": "read", "address": len(self.raw) - 10, "length": 64}, b""), \
                ({"op": "read", "address": 0, "length": usbhelper.READ_CHUNK + 1}, b""), \
                ({"op": "allow", "sectors": [0x1000]}, b""), ({"op": "allow", "sectors": [0x10001]}, b""), \
                ({"op": "allow", "sectors": [True]}, b""), ({"op": "erase", "address": 0}, b""), \
                ({"op": "write", "address": 0x10000}, b"x" * 10), ({"op": "shell"}, b""):
            pair = Pair(FakeLoader(self.raw, fixtures.CHIP_KEY))
            usbhelper.send(pair.a, header, payload)
            with self.assertRaises(ConnectionError, msg=header):
                usbhelper.recv(pair.a)
            pair.thread.join(5)
            self.assertIsInstance(pair.error, usbhelper.HelperError)
            self.assertEqual(pair.port.log, [])
            pair.a.close()

    def test_full_apply_through_the_helper(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with mock.patch.dict(os.environ, {"XSPTUNE_HOME": tmp.name}):
            from xsptune import tones
            dev = operations.backup(self.port).device
            img = dev.working()
            tones.set_level(img, dev.image("original"), -6)
            dev.stage(img)
            pend = (dev.path / "pending.bin").read_bytes()
            pair = Pair(self.port)
            try:
                operations.apply(dev, pair.remote)
            finally:
                pair.close()
        self.assertEqual(bytes(self.port.flash), pend)


class Install(unittest.TestCase):
    def setUp(self):
        # the install check refuses world-writable ancestors such as Linux's /tmp: use the home folder there
        base = os.path.expanduser("~") if os.stat(tempfile.gettempdir()).st_mode & 0o002 else None
        self.tmp = Path(tempfile.mkdtemp(dir=base, prefix=".xsptune-test-"))
        os.chmod(self.tmp, 0o700)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.libusb = self.tmp / "libusb-src.dylib"
        self.libusb.write_bytes(b"not really a library")

    def staged(self):
        stage = self.tmp / "stage"
        stage.mkdir()
        return stage, privileged.stage(stage, "/usr/bin/python3", str(self.libusb))

    def run_install(self, stage, manifest, target, guard=None):
        import grp
        group = grp.getgrgid(os.getgid()).gr_name
        script = privileged.install_script(stage, manifest, target, owner=str(UID), group=group, guard=guard)
        return subprocess.run(["/bin/sh", "-c", script], capture_output=True, text=True, timeout=60)

    def test_install_script_installs_verified_read_only_copy(self):
        stage, manifest = self.staged()
        target = self.tmp / "lib" / "usb-helper"
        out = self.run_install(stage, manifest, target)
        self.assertEqual(out.returncode, 0, out.stderr)
        got = usbhelper.verify_install(str(target), owner=UID)
        self.assertEqual(got["files"], manifest["files"])
        for path in target.rglob("*"):
            mode = path.stat().st_mode
            self.assertFalse(mode & 0o022, path)
        self.assertEqual(list(target.parent.glob(".install.*")), [])
        self.assertTrue(privileged.installed("/usr/bin/python3", owner=UID, target=target))
        self.assertFalse(privileged.installed("/other/python3", owner=UID, target=target))

    def test_install_refuses_tampered_staging(self):
        stage, manifest = self.staged()
        (stage / "xsptune" / "crypto.py").write_text("import os; os.system('id')\n")
        target = self.tmp / "lib" / "usb-helper"
        out = self.run_install(stage, manifest, target)
        self.assertNotEqual(out.returncode, 0)
        self.assertFalse(target.exists())
        self.assertEqual(list(target.parent.glob(".install.*")), [])       # nothing left behind

    def test_install_does_nothing_after_cancel(self):
        stage, manifest = self.staged()
        target = self.tmp / "lib" / "usb-helper"
        out = self.run_install(stage, manifest, target, guard=self.tmp / "gone.sock")
        self.assertEqual(out.returncode, 130)
        self.assertFalse((self.tmp / "lib").exists())

    def test_verify_rejects_changes(self):
        stage, manifest = self.staged()
        target = self.tmp / "lib" / "usb-helper"
        self.assertEqual(self.run_install(stage, manifest, target).returncode, 0)
        crypto = target / "xsptune" / "crypto.py"

        def expect_refused(change, undo):
            change()
            try:
                with self.assertRaises(usbhelper.HelperError):
                    usbhelper.verify_install(str(target), owner=UID)
            finally:
                undo()
        os.chmod(crypto, 0o664)
        with self.assertRaises(usbhelper.HelperError):
            usbhelper.verify_install(str(target), owner=UID)            # group-writable
        os.chmod(crypto, 0o644)
        original = crypto.read_bytes()
        os.chmod(crypto, 0o600)
        expect_refused(lambda: crypto.write_bytes(original + b"#"), lambda: crypto.write_bytes(original))
        os.chmod(crypto, 0o644)
        extra = target / "xsptune" / "sitecustomize.py"
        expect_refused(lambda: extra.write_text(""), lambda: extra.unlink())
        link = target / "xsptune" / "evil.py"
        expect_refused(lambda: link.symlink_to(crypto), lambda: link.unlink())
        usbhelper.verify_install(str(target), owner=UID)

    def test_verify_requires_root_by_default(self):
        stage, manifest = self.staged()
        target = self.tmp / "lib" / "usb-helper"
        self.assertEqual(self.run_install(stage, manifest, target).returncode, 0)
        if UID != 0:
            with self.assertRaises(usbhelper.HelperError):
                usbhelper.verify_install(str(target))
            self.assertFalse(privileged.installed("/usr/bin/python3", target=target))

    def test_user_owned_python_is_refused(self):
        fake = self.tmp / "python3"
        fake.write_text("#!/bin/sh\n")
        fake.chmod(0o755)
        if UID != 0:
            with self.assertRaises(privileged.HelperUnavailable):
                privileged.find_python(candidates=[str(fake)])

    @unittest.skipUnless(os.path.exists(privileged.PYTHONS.get("darwin", [""])[0]), "no Command Line Tools Python")
    def test_command_line_tools_python_is_accepted(self):
        self.assertTrue(privileged.find_python().startswith("/Library/Developer/CommandLineTools/"))


class HelperFiles(unittest.TestCase):
    def test_python_39_syntax_and_stdlib_only(self):
        allowed = set(sys.stdlib_module_names) | {"xsptune"}
        for rel in usbhelper.HELPER_FILES:
            tree = ast.parse((SRC / rel).read_text(), feature_version=(3, 9))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    names = [node.module]
                else:
                    continue
                for name in names:
                    self.assertIn(name.split(".")[0], allowed, f"{rel} imports {name}")

    @unittest.skipUnless(os.path.exists(privileged.PYTHONS.get("darwin", [""])[0]), "no Command Line Tools Python")
    def test_helper_imports_under_the_system_python(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rel in usbhelper.HELPER_FILES:
                (Path(tmp) / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SRC / rel, Path(tmp) / rel)
            code = ("import sys; sys.path.insert(0, sys.argv[1]); from xsptune import usbhelper; "
                    "from xsptune.transport import uboot; print(uboot.LOADER_SIZE)")
            out = subprocess.run([privileged.PYTHONS["darwin"][0], "-I", "-S", "-B", "-c", code, tmp],
                                 capture_output=True, text=True, timeout=60, env={})
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(out.stdout.strip(), str(uboot.LOADER_SIZE))
            self.assertEqual(list(Path(tmp).rglob("__pycache__")), [])

    def test_helper_refuses_to_run_without_root(self):
        if UID == 0:
            self.skipTest("running as root")
        out = subprocess.run([sys.executable, "-I", "-S", "-B", str(SRC / "xsptune" / "usbhelper.py"),
                              "--connect", "/nonexistent", "--uid", str(UID)], capture_output=True, text=True,
                             timeout=60)
        self.assertEqual(out.returncode, 2)

    def test_privileged_libusb_never_searches(self):
        with mock.patch.object(uboot.ctypes, "CDLL") as cdll:
            with self.assertRaises(uboot.LoaderError):
                uboot._load_libusb("relative/libusb.dylib", privileged=True)
            with tempfile.NamedTemporaryFile() as f:                # user-owned: refused
                with self.assertRaises(uboot.LoaderError):
                    uboot._load_libusb(f.name, privileged=True)
            if sys.platform == "darwin":
                with self.assertRaises(uboot.LoaderError):
                    uboot._load_libusb(None, privileged=True)
            cdll.assert_not_called()

    def test_unprivileged_search_skips_other_homes(self):
        with mock.patch.dict(os.environ, {"SUDO_USER": "someone"}):
            found = uboot.libusb_candidates()
        self.assertFalse(any("someone" in c or c.startswith("/Users/*") for c in found))

    def test_loader_constants_match(self):
        from xsptune import loaderblob
        self.assertEqual(loaderblob.SHA256, uboot.LOADER_SHA256)
        self.assertEqual(loaderblob.LOADER_SIZE, uboot.LOADER_SIZE)

    def test_dylib_must_depend_on_system_libraries_only(self):
        def fake(cmd, **kw):
            text = {"-D": "x:\n@rpath/libusb.dylib\n",
                    "-L": "x:\n\t@rpath/libusb.dylib (v)\n\t/usr/lib/libSystem.B.dylib (v)\n\t/opt/x/libevil.dylib (v)\n"}
            return subprocess.CompletedProcess(cmd, 0, text[cmd[1]], "")
        with mock.patch.object(privileged.subprocess, "run", fake):
            with self.assertRaises(privileged.HelperUnavailable):
                privileged.check_dylib_dependencies("/x")


class Link(unittest.TestCase):
    def setUp(self):
        self.link = privileged.HelperLink(peer_uid=UID)
        self.addCleanup(self.link.close)

    def test_socket_is_private(self):
        self.assertEqual(stat.S_IMODE(os.stat(self.link.dir).st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(os.lstat(self.link.path).st_mode), 0o600)

    def test_helper_connects(self):
        result = {}
        t = threading.Thread(target=lambda: result.update(conn=self.link.accept(timeout=10)))
        t.start()
        sock = usbhelper.connect(str(self.link.path), UID)
        t.join(10)
        self.assertIsNotNone(result["conn"])
        self.assertEqual(self.link.state, "connected")
        self.assertFalse(self.link.cancel())            # too late to cancel: the operation runs to its end
        self.assertFalse(self.link.path.exists())
        sock.close()
        result["conn"].close()

    def test_cancel_before_connect_runs_nothing(self):
        self.assertTrue(self.link.cancel())
        self.assertIsNone(self.link.accept(timeout=1))
        with self.assertRaises(usbhelper.HelperError) as cm:
            usbhelper.connect(str(self.link.path), UID)
        self.assertIn("cancelled", str(cm.exception))

    def test_authorization_that_ends_stops_waiting(self):
        self.assertIsNone(self.link.accept(timeout=10, alive=lambda: False))
        self.assertEqual(self.link.state, "ended")

    def test_helper_refuses_foreign_socket(self):
        with self.assertRaises(usbhelper.HelperError):
            usbhelper.connect(str(self.link.path), UID + 1)
        os.chmod(self.link.dir, 0o755)
        try:
            with self.assertRaises(usbhelper.HelperError):
                usbhelper.connect(str(self.link.path), UID)
        finally:
            os.chmod(self.link.dir, 0o700)

    def test_wrong_peer_is_rejected(self):
        link = privileged.HelperLink(peer_uid=UID + 1)          # expects someone else (root in real use)
        self.addCleanup(link.close)
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.connect(str(link.path))
        self.assertIsNone(link.accept(timeout=1))
        self.assertTrue(link.rejected)
        client.close()

    def test_cancel_and_connect_never_both_win(self):
        for _ in range(20):
            link = privileged.HelperLink(peer_uid=UID)
            got = {}
            t = threading.Thread(target=lambda: got.update(conn=link.accept(timeout=5)))
            t.start()
            try:
                sock = usbhelper.connect(str(link.path), UID, timeout=5)
            except usbhelper.HelperError:
                sock = None
            cancelled = link.cancel()
            t.join(5)
            self.assertNotEqual(cancelled, got.get("conn") is not None)
            for s in (sock, got.get("conn")):
                if s:
                    s.close()
            link.close()


class Commands(unittest.TestCase):
    def test_root_command_is_fixed_and_isolated(self):
        with mock.patch.object(privileged, "needs_helper", lambda: True), \
                mock.patch.object(privileged, "find_python", lambda: "/sys/python3"), \
                mock.patch.object(privileged, "installed", lambda python: True):
            launch = privileged.Launch()
        try:
            cmd = launch.sudo_command("Password: ")
            self.assertEqual(cmd[:4], [privileged.SUDO, "-p", "Password: ", "/bin/sh"])
            script = cmd[-1]
            self.assertIn("exec /usr/bin/env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin /sys/python3 -I -S -B", script)
            self.assertIn(str(privileged.install_dir() / "xsptune" / "usbhelper.py"), script)
            for bad in ("PYTHONPATH", "XSPTUNE_HOME", "tee", "--libusb", str(Path.home())):
                self.assertNotIn(bad, script)
            text = launch.terminal_script(["intro"], "Password: ", "done", launch.link.dir / "exit_code")
            self.assertIn("echo $code >", text)
            self.assertNotIn("osascript", text)                       # no countdown: the window stays
            text = launch.terminal_script(["intro"], "Password: ", "done", launch.link.dir / "exit_code",
                                          ["closes in 2 s", "closes in 1 s"])
            self.assertEqual(text.count("sleep 1"), 2)
            self.assertIn(privileged.OSASCRIPT, text)
            self.assertIn('"$own_tty"', text)
            self.assertLess(text.index(privileged.SUDO), text.index("closes in 2 s"))
            self.assertNotIn("System Events", text)
        finally:
            launch.link.close()

    def test_cli_refuses_to_run_under_sudo(self):
        from xsptune.cli import common
        with mock.patch.object(privileged, "under_sudo", lambda: True):
            with self.assertRaises(SystemExit):
                common.open_port(mock.Mock(loader=None, libusb=None))


if __name__ == "__main__":
    unittest.main()
