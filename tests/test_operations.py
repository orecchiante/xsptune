import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))

import fixtures  # noqa: E402
from fake_loader import Disconnected, FakeLoader  # noqa: E402
from xsptune import cfgtool, operations, tones  # noqa: E402
from xsptune.image import changed_sectors  # noqa: E402
from xsptune.transport.uboot import Refused  # noqa: E402
POSIX = unittest.skipIf(os.name == "nt", "POSIX file permissions (not used on Windows)")



class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["XSPTUNE_HOME"] = self.tmp.name
        self.raw = fixtures.build()
        self.port = FakeLoader(self.raw, fixtures.CHIP_KEY)
        self.dev = operations.backup(self.port).device

    def tearDown(self):
        self.tmp.cleanup()

    def stage_quieter(self, db=-6):
        img = self.dev.working()
        tones.set_level(img, self.dev.image("original"), db)
        self.dev.stage(img)
        return (self.dev.path / "pending.bin").read_bytes()

    def stage_rename(self, name="Renamed"):
        img = self.dev.working()
        items = cfgtool.parse(img.resource_bytes("cfg_tool.bin"))
        cfgtool.set_bt_name(items, name)
        img.replace_resource("cfg_tool.bin", cfgtool.build(items))
        self.dev.stage(img)
        return (self.dev.path / "pending.bin").read_bytes()


class Backup(Base):
    def test_first_backup_is_original(self):
        self.assertTrue((self.dev.path / "original.bin").exists())
        self.assertEqual((self.dev.path / "current.bin").read_bytes(), self.raw)

    def test_second_backup_reports_changes(self):
        self.port.flash[0xE3100] ^= 0xFF          # VM: changes as the speaker is used
        self.port.flash[0x10100] ^= 0xFF          # inside a tone's data (not a header)
        r = operations.backup(self.port)
        self.assertFalse(r.first)
        self.assertEqual(r.changed_sectors, [0x10000, 0xE3000])
        self.assertEqual(r.unexpected_sectors, [0x10000])
        self.assertTrue(r.problems)               # the tone's CRC no longer matches
        self.assertFalse(r.accepted)

    def test_second_backup_accepts_vm_changes(self):
        self.port.flash[0xE3100] ^= 0xFF
        r = operations.backup(self.port)
        self.assertTrue(r.accepted)
        self.assertEqual((self.dev.path / "current.bin").read_bytes(), bytes(self.port.flash))

    def test_unreadable_image_rejected(self):
        self.port.flash[0x10000] ^= 0xFF          # tone directory header
        with self.assertRaises(ValueError):
            operations.backup(self.port)


class Apply(Base):
    def test_success(self):
        pend = self.stage_quieter()
        events = []
        r = operations.apply(self.dev, self.port, events.append)
        self.assertEqual(bytes(self.port.flash), pend)
        self.assertTrue(r.written)
        self.assertFalse(self.dev.has_pending())
        self.assertEqual([e["status"] for e in events if e["stage"] == "sector"], ["written"] * len(r.written))

    def test_only_planned_sectors_touched(self):
        pend = self.stage_rename()
        operations.apply(self.dev, self.port)
        touched = {a for _, a in self.port.log}
        self.assertEqual(touched, set(changed_sectors(self.raw, pend)))

    def test_nothing_pending(self):
        with self.assertRaises(operations.OperationError) as cm:
            operations.apply(self.dev, self.port)
        self.assertEqual(cm.exception.code, "nothing_pending")

    def test_wrong_device(self):
        self.stage_quieter()
        other = FakeLoader(self.raw, fixtures.CHIP_KEY ^ 0x0F0F)
        with self.assertRaises(operations.OperationError) as cm:
            operations.apply(self.dev, other)
        self.assertEqual(cm.exception.code, "wrong_device")
        self.assertEqual(other.log, [])

    def test_flash_changed_since_backup(self):
        pend = self.stage_quieter()
        first = changed_sectors(self.raw, pend)[0]
        self.port.flash[first + 7] ^= 0x01
        with self.assertRaises(operations.OperationError) as cm:
            operations.apply(self.dev, self.port)
        self.assertEqual(cm.exception.code, "mismatch")
        self.assertEqual(self.port.log, [])

    def test_erase_without_effect_stops(self):
        pend = self.stage_quieter()
        first = changed_sectors(self.raw, pend)[0]
        self.port.erase_ignored.add(first)
        with self.assertRaises(operations.OperationError) as cm:
            operations.apply(self.dev, self.port)
        self.assertEqual(cm.exception.code, "erase_no_effect")
        self.assertEqual(self.port.log, [("erase", first)])
        self.assertEqual(bytes(self.port.flash), self.raw)

    def test_verify_failure_then_resume(self):
        pend = self.stage_rename()
        sectors = changed_sectors(self.raw, pend)
        self.port.corrupt_write.add(sectors[-1])
        with self.assertRaises(operations.OperationError) as cm:
            operations.apply(self.dev, self.port)
        self.assertEqual(cm.exception.code, "verify_failed")
        self.assertTrue(self.dev.has_pending())
        operations.apply(self.dev, self.port)               # resumes and rewrites the bad sector
        self.assertEqual(bytes(self.port.flash), pend)
        self.assertFalse(self.dev.has_pending())

    def test_disconnect_then_resume(self):
        pend = self.stage_quieter(-12)
        self.assertGreater(len(changed_sectors(self.raw, pend)), 0)
        self.port.fail_after_ops = 1                         # dies right after the first erase
        with self.assertRaises(Disconnected):
            operations.apply(self.dev, self.port)
        self.port.fail_after_ops = None
        operations.apply(self.dev, self.port)
        self.assertEqual(bytes(self.port.flash), pend)
        self.assertEqual(self.dev.meta.get("in_progress"), [])

    def test_refuses_sectors_outside_editable_area(self):
        img = self.dev.working()
        img.logical[0x2100] ^= 0xFF                          # inside the application directory area
        self.dev.stage(img)
        with self.assertRaises(operations.OperationError) as cm:
            operations.apply(self.dev, self.port)
        self.assertIn(cm.exception.code, ("outside_editable", "invalid_checksums"))
        self.assertEqual(self.port.log, [])

    def test_filter_blocks_unplanned_write(self):
        self.port.allow_writes([0x10000])
        with self.assertRaises(Refused):
            self.port.erase_sector(0x0)

    def test_restore_returns_to_backup(self):
        self.stage_quieter()
        operations.apply(self.dev, self.port)
        img = self.dev.working()
        tones.set_level(img, self.dev.image("original"), 0)
        self.dev.stage(img)
        operations.apply(self.dev, self.port)
        self.assertEqual(bytes(self.port.flash), self.raw)


class Adopt(Base):
    def test_rejects_other_device_image(self):
        other = bytearray(self.raw)
        other[0x500] ^= 0xFF                                  # boot area differs
        with self.assertRaises(operations.OperationError):
            operations.adopt_original(self.dev, bytes(other))

    def test_accepts_same_device(self):
        operations.adopt_original(self.dev, self.raw)


class Integrity(Base):
    """Regression tests for the write-integrity findings."""

    def test_every_planned_sector_is_checked_before_the_first_erase(self):
        pend = self.stage_rename()
        last = changed_sectors(self.raw, pend)[-1]
        self.port.flash[last + 0x20] ^= 0x01
        with self.assertRaises(operations.OperationError) as cm:
            operations.apply(self.dev, self.port)
        self.assertEqual(cm.exception.code, "mismatch")
        self.assertEqual(self.port.log, [])

    def test_identity_includes_boot_area_and_application_directory(self):
        self.stage_quieter()
        for addr in (0x500, 0x2010):
            other = FakeLoader(self.raw, fixtures.CHIP_KEY)
            other.flash[addr] ^= 0x01
            with self.assertRaises(operations.OperationError) as cm:
                operations.apply(self.dev, other)
            self.assertEqual(cm.exception.code, "wrong_device")
            self.assertEqual(other.log, [])
        other = FakeLoader(self.raw, fixtures.CHIP_KEY, flash_id=0x856015)
        with self.assertRaises(operations.OperationError):
            operations.apply(self.dev, other)

    def test_tampered_current_outside_editable_is_refused(self):
        self.stage_quieter()
        cur = bytearray((self.dev.path / "current.bin").read_bytes())
        cur[0x30000] ^= 0x01                           # program area (logical == raw sector, still parses)
        from xsptune.workspace import private_write
        private_write(self.dev.path / "current.bin", bytes(cur))
        with self.assertRaises(operations.OperationError) as cm:
            operations.apply(self.dev, self.port)
        self.assertEqual(cm.exception.code, "outside_editable")
        self.assertEqual(self.port.log, [])

    def test_staged_layout_change_is_refused(self):
        img = self.dev.working()
        e = img.layout.tone("beep.mp3")
        import struct
        from xsptune import jlfs
        struct.pack_into("<I", img.logical, e.address + 8, e.size - 144)      # shrink a file
        jlfs.write_entry_crcs(img.logical, e, e.size - 144)
        jlfs.write_entry_crcs(img.logical, img.layout.tone_dir, img.layout.tone_dir.size - 32)
        self.dev.stage(img)
        with self.assertRaises(operations.OperationError) as cm:
            operations.apply(self.dev, self.port)
        self.assertEqual(cm.exception.code, "outside_editable")
        self.assertEqual(self.port.log, [])

    def test_uses_the_data_validated_at_the_start(self):
        pend = self.stage_quieter()
        dev, port = self.dev, self.port
        real_read = port.read
        changed = []

        def read(address, length, progress=None):
            if not changed and port.log:                # first erase done: swap pending.bin on disk
                img = dev.working()
                from xsptune import tones as t
                t.set_level(img, dev.image("original"), -12)
                from xsptune.workspace import private_write
                private_write(dev.path / "pending.bin", img.to_raw())
                changed.append(True)
            return real_read(address, length, progress)
        port.read = read
        operations.apply(dev, port)
        self.assertTrue(changed)
        self.assertEqual(bytes(port.flash), pend)
        self.assertEqual((dev.path / "current.bin").read_bytes(), pend)
        self.assertTrue(dev.has_pending())             # the newer staged change is kept for later

    @unittest.skipIf(sys.platform == "win32", "uses fcntl in the helper process")
    def test_concurrent_operation_is_refused(self):
        import subprocess
        self.stage_quieter()
        code = ("import fcntl,os,sys,time; fd=os.open(sys.argv[1], os.O_RDWR|os.O_CREAT, 0o600); "
                "fcntl.flock(fd, fcntl.LOCK_EX); print('locked', flush=True); time.sleep(30)")
        holder = subprocess.Popen([sys.executable, "-c", code, os.path.join(self.tmp.name, ".lock")],
                                  stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(holder.stdout.readline().strip(), "locked")
            from xsptune.workspace import Busy
            with self.assertRaises(Busy):
                operations.apply(self.dev, self.port)
            with self.assertRaises(Busy):
                operations.backup(self.port)
            with self.assertRaises(Busy):
                self.dev.discard()
        finally:
            holder.kill()
            holder.wait()
            holder.stdout.close()
        self.assertEqual(self.port.log, [])
        operations.apply(self.dev, self.port)

    def test_interruption_is_logged_and_resumable(self):
        pend = self.stage_rename()
        self.port.fail_after_ops = 1
        real_erase = self.port.erase_sector

        def erase(address):                             # e.g. Ctrl-C or the window closing mid-write
            real_erase(address)
            raise KeyboardInterrupt
        self.port.erase_sector = erase
        with self.assertRaises(KeyboardInterrupt):
            operations.apply(self.dev, self.port)
        from xsptune.workspace import Device
        meta = Device(self.dev.path).meta
        self.assertEqual(meta["history"][-1]["result"], "interrupted")
        self.assertEqual(len(meta["in_progress"]), 1)
        self.port.erase_sector = real_erase
        self.port.fail_after_ops = None
        dev = Device(self.dev.path)
        operations.apply(dev, self.port)
        self.assertEqual(bytes(self.port.flash), pend)
        self.assertEqual(dev.meta["history"][-1]["result"], "done")
        self.assertEqual(dev.meta["in_progress"], [])

    def test_progress_is_committed_sector_by_sector(self):
        pend = self.stage_rename()
        first = changed_sectors(self.raw, pend)[0]

        def stop(event):                                # the process dies right after a verified sector
            if event.get("status") == "written":
                raise SystemExit("killed")
        with self.assertRaises(SystemExit):
            operations.apply(self.dev, self.port, stop)
        cur = (self.dev.path / "current.bin").read_bytes()
        self.assertEqual(cur[first:first + 0x1000], pend[first:first + 0x1000])

    def test_write_map_excludes_boot_and_directory(self):
        orig = self.dev.image("original")
        allowed = operations.writable_sectors(orig)
        self.assertTrue(allowed)
        self.assertTrue(all(0x3000 <= s < orig.app_end for s in allowed))


class BackupIntegrity(Base):
    def test_backup_with_bad_checksums_does_not_replace_current(self):
        self.port.flash[0x10100] ^= 0xFF
        r = operations.backup(self.port)
        self.assertFalse(r.accepted)
        self.assertTrue(r.path.name.endswith("-rejected.bin"))
        self.assertEqual((self.dev.path / "current.bin").read_bytes(), self.raw)
        self.assertFalse(self.dev.meta["backups"][-1]["accepted"] if False else
                         __import__("json").loads((self.dev.path / "device.json").read_text())["backups"][-1]["accepted"])

    def test_first_backup_with_bad_checksums_creates_no_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["XSPTUNE_HOME"] = tmp
            raw = bytearray(self.raw)
            raw[0x10100] ^= 0xFF
            with self.assertRaises(operations.OperationError):
                operations.backup(FakeLoader(bytes(raw), fixtures.CHIP_KEY))
            self.assertEqual(list(__import__("pathlib").Path(tmp).glob("*/original.bin")), [])
            os.environ["XSPTUNE_HOME"] = self.tmp.name

    def test_unstable_read_saves_nothing(self):
        before = sorted(p.name for p in (self.dev.path / "backups").iterdir())
        reads = []
        real = self.port.read

        def flaky(address, length, progress=None):
            reads.append(1)
            data = bytearray(real(address, length, progress))
            if len(reads) == 2:
                data[5] ^= 1
            return bytes(data)
        self.port.read = flaky
        with self.assertRaises(operations.OperationError) as cm:
            operations.backup(self.port)
        self.assertEqual(cm.exception.code, "unstable_backup")
        self.assertEqual(sorted(p.name for p in (self.dev.path / "backups").iterdir()), before)

    @POSIX
    def test_files_are_private(self):
        import stat
        self.assertEqual(stat.S_IMODE(os.stat(self.dev.path).st_mode), 0o700)
        for p in [*self.dev.path.glob("*.bin"), *self.dev.path.glob("backups/*.bin"), self.dev.path / "device.json"]:
            self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600, p)

    @POSIX
    def test_existing_workspace_is_tightened_and_links_refused(self):
        import stat
        from xsptune.workspace import Device
        os.chmod(self.dev.path / "current.bin", 0o644)
        os.chmod(self.dev.path, 0o755)
        dev = Device(self.dev.path)
        self.assertEqual(stat.S_IMODE(os.stat(dev.path / "current.bin").st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(dev.path).st_mode), 0o700)
        target = os.path.join(self.tmp.name, "elsewhere.bin")
        open(target, "wb").close()
        os.unlink(dev.path / "pending.bin") if (dev.path / "pending.bin").exists() else None
        os.symlink(target, dev.path / "pending.bin")
        with self.assertRaises((RuntimeError, OSError)):
            Device(self.dev.path)


class Loaderblob(unittest.TestCase):
    def test_download_limits(self):
        from unittest import mock
        from xsptune import loaderblob

        class Response:
            def __init__(self, url, body, length=None):
                self.url, self.body = url, body
                self.headers = {"Content-Length": length} if length else {}

            def geturl(self):
                return self.url

            def read(self, n):
                return self.body[:n]

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        with tempfile.TemporaryDirectory() as tmp:
            for response in (Response("https://evil.example/x", b"x"), Response(loaderblob.URL, b"x", "99999999")):
                with mock.patch.object(loaderblob.urllib.request, "urlopen", lambda *a, **k: response):
                    with self.assertRaises(RuntimeError):
                        loaderblob.get(__import__("pathlib").Path(tmp))
            big = Response(loaderblob.URL, b"x" * (loaderblob.LOADER_SIZE * 4))
            with mock.patch.object(loaderblob.urllib.request, "urlopen", lambda *a, **k: big):
                with self.assertRaises(RuntimeError):
                    loaderblob.get(__import__("pathlib").Path(tmp))
            self.assertFalse(os.path.exists(os.path.join(tmp, "br28loader.bin")))

    @POSIX
    def test_foreign_cache_is_replaced(self):
        """A cached loader that is not this user's own file (left by an older version run as root, or a
        link) is never read: it is removed and the verified loader fetched again."""
        import hashlib
        from pathlib import Path
        from unittest import mock
        from xsptune import loaderblob
        blob = b"B" * loaderblob.LOADER_SIZE
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            target = Path(other) / "elsewhere.bin"
            target.write_bytes(b"not the loader")
            cache = Path(tmp) / "br28loader.bin"
            cache.symlink_to(target)
            with mock.patch.object(loaderblob, "SHA256", hashlib.sha256(blob).hexdigest()), \
                    mock.patch.object(loaderblob, "_download", lambda: blob):
                self.assertEqual(loaderblob.get(Path(tmp)), blob)
            self.assertFalse(cache.is_symlink())
            self.assertEqual(cache.read_bytes(), blob)
            self.assertEqual(cache.stat().st_mode & 0o777, 0o600)
            self.assertEqual(target.read_bytes(), b"not the loader")


if __name__ == "__main__":
    unittest.main()
