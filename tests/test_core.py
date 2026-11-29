import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))

import fixtures  # noqa: E402
from xsptune import cfgtool, crypto, effects, tones  # noqa: E402
from xsptune.image import FlashImage, changed_sectors  # noqa: E402
from xsptune.transport.uboot import CommandFilter, Refused, _cdb, ERASE_SECTOR, WRITE_FLASH, WRITE_MEMORY  # noqa: E402
POSIX = unittest.skipIf(os.name == "nt", "POSIX file permissions (not used on Windows)")



class Crypto(unittest.TestCase):
    def test_crc16_xmodem(self):
        self.assertEqual(crypto.crc16(b"123456789"), 0x31C3)

    def test_enc_stream_known(self):
        self.assertEqual(crypto.enc_stream(0x0001, 3), bytes([0x01, 0x02, 0x04]))

    def test_sfc_involution(self):
        data = os.urandom(256)
        enc = crypto.sfc_crypt(data, 0x3000, 0x1A2B, 0x2000)
        self.assertNotEqual(enc, data)
        self.assertEqual(crypto.sfc_crypt(enc, 0x3000, 0x1A2B, 0x2000), data)

    def test_sfc_requires_alignment(self):
        with self.assertRaises(ValueError):
            crypto.sfc_crypt(b"x" * 32, 0x2010, 1, 0x2000)


class Image(unittest.TestCase):
    def setUp(self):
        self.raw = fixtures.build()
        self.img = FlashImage(self.raw, fixtures.CHIP_KEY)

    def test_layout(self):
        lay = self.img.layout
        self.assertEqual(lay.app_end, fixtures.VM)
        self.assertEqual([t.name for t in lay.tones], ["beep.mp3", "1.wtg"])
        self.assertEqual([r.name for r in lay.resources], ["cfg_tool.bin", "eq_cfg_hw.bin", "p11_code.bin"])
        self.assertEqual(self.img.validate(), [])

    def test_roundtrip(self):
        self.assertEqual(self.img.to_raw(), self.raw)

    def test_wrong_key_rejected(self):
        with self.assertRaises(ValueError):
            FlashImage(self.raw, fixtures.CHIP_KEY ^ 1)

    def corrupted(self, change):
        import struct
        from xsptune import jlfs
        img = FlashImage(self.raw, fixtures.CHIP_KEY)
        change(img, struct, jlfs)
        return img.to_raw()

    def test_structural_limits(self):
        def overlap(img, struct, jlfs):              # second tone points at the first tone's data
            a, b = img.layout.tones
            struct.pack_into("<I", img.logical, b.address + 4, a.offset)
            jlfs.write_entry_crcs(img.logical, b, b.size)

        def huge_tone(img, struct, jlfs):            # a tone larger than its directory
            b = img.layout.tones[1]
            struct.pack_into("<I", img.logical, b.address + 8, 0x100000)
            jlfs.write_entry_crcs(img.logical, b, 16)

        def tiny_resource(img, struct, jlfs):        # a resource smaller than its own header
            e = img.layout.resource("p11_code.bin")
            struct.pack_into("<I", img.logical, e.address + 8, 8)
            jlfs.write_entry_crcs(img.logical, e, 0)

        def no_cfg(img, struct, jlfs):               # the configuration file is missing
            e = img.layout.resource("cfg_tool.bin")
            img.logical[e.address + 16:e.address + 32] = b"cfg_toolX.bin".ljust(16, b"\0")
            jlfs.write_entry_crcs(img.logical, e, e.size - 32)
        for change in (overlap, huge_tone, tiny_resource, no_cfg):
            with self.assertRaises(ValueError, msg=change.__name__):
                FlashImage(self.corrupted(change), fixtures.CHIP_KEY)

    def test_input_types(self):
        with self.assertRaises(ValueError):
            FlashImage(self.raw[:-1], fixtures.CHIP_KEY)
        with self.assertRaises(ValueError):
            FlashImage(self.raw, 0x10000)
        with self.assertRaises(TypeError):
            FlashImage("x" * len(self.raw), fixtures.CHIP_KEY)


class Tones(unittest.TestCase):
    def setUp(self):
        self.orig = FlashImage(fixtures.build(), fixtures.CHIP_KEY)

    def test_set_and_restore(self):
        img = self.orig.copy()
        self.assertEqual(tones.set_level(img, self.orig, -12), ["beep.mp3"])
        self.assertEqual(img.validate(), [])
        levels = {t["name"]: t.get("db_vs_original") for t in tones.list_tones(img, self.orig)}
        self.assertEqual(levels["beep.mp3"], -12.0)
        self.assertEqual(tones.set_level(img, self.orig, -12), [])        # idempotent
        tones.set_level(img, self.orig, 0)
        self.assertEqual(img.to_raw(), self.orig.to_raw())

    def test_rejects_bad_levels(self):
        img = self.orig.copy()
        for db in (-13, 3):
            with self.assertRaises(ValueError):
                tones.set_level(img, self.orig, db)

    def test_changes_stay_in_editable_sectors(self):
        img = self.orig.copy()
        tones.set_level(img, self.orig, -6)
        sectors = changed_sectors(self.orig.to_raw(), img.to_raw())
        self.assertTrue(sectors and set(sectors) <= img.layout.editable_sectors())


class SoundSets(unittest.TestCase):
    """XSPtune's own tone sets, with a temporary set folder (the fixture's tone is ``beep.mp3``)."""

    def setUp(self):
        from xsptune import tonesets
        self.tonesets, self.old_dir = tonesets, tonesets.DIR
        self.tmp = tempfile.TemporaryDirectory()
        tonesets.DIR = __import__("pathlib").Path(self.tmp.name)
        self.orig = FlashImage(fixtures.build(), fixtures.CHIP_KEY)
        other = bytearray(fixtures.mp3(gain=140))
        other[50] = 0x5A                                    # different audio (outside the gain bits)
        (tonesets.DIR / "soft").mkdir()
        (tonesets.DIR / "soft" / "beep.mp3").write_bytes(bytes(other))
        (tonesets.DIR / "classic").mkdir()
        (tonesets.DIR / "classic" / "beep.mp3").write_bytes(fixtures.mp3(frames=5))     # wrong size: ignored

    def tearDown(self):
        self.tonesets.DIR = self.old_dir
        self.tmp.cleanup()

    def beep(self, img):
        return next(t for t in tones.list_tones(img, self.orig) if t["name"] == "beep.mp3")

    def test_recognised_at_any_level(self):
        a = fixtures.mp3(gain=150)
        self.assertTrue(tones.same_sound(a, tones.shift_gain(a, -8)))
        b = bytearray(a)
        b[60] ^= 1
        self.assertFalse(tones.same_sound(a, bytes(b)))

    def test_sound_keeps_level_and_restores(self):
        img = self.orig.copy()
        self.assertEqual(self.beep(img)["sounds"], ["original", "soft"])     # classic has the wrong size
        tones.set_level(img, self.orig, -6)
        self.assertEqual(tones.set_sound(img, self.orig, "soft"), ["beep.mp3"])
        self.assertEqual((self.beep(img)["sound"], self.beep(img)["db_vs_original"]), ("soft", -6.0))
        self.assertEqual(img.validate(), [])
        tones.set_level(img, self.orig, -12)                                # level keeps the sound
        self.assertEqual((self.beep(img)["sound"], self.beep(img)["db_vs_original"]), ("soft", -12.0))
        tones.restore(img, self.orig)
        self.assertEqual(img.to_raw(), self.orig.to_raw())

    def test_plan_and_revert(self):
        from xsptune import edits, operations
        with tempfile.TemporaryDirectory() as home:
            old = os.environ.get("XSPTUNE_HOME")
            os.environ["XSPTUNE_HOME"] = home
            try:
                from xsptune.workspace import Device
                dev = Device.open_or_create(0x856014, fixtures.CHIP_KEY, len(fixtures.build()))
                dev.add_backup(fixtures.build())
                edits.set_sound(dev, "soft", None, -3.0)
                change = operations.plan(dev).changes[0]
                self.assertEqual((change["sound_from"], change["sound_to"], change["to"]), ("original", "soft", -3.0))
                edits.revert(dev, [change])
                self.assertFalse(dev.has_pending())
                with self.assertRaises(ValueError):
                    edits.set_sound(dev, "classic", ["beep.mp3"])
            finally:
                os.environ.pop("XSPTUNE_HOME")
                if old is not None:
                    os.environ["XSPTUNE_HOME"] = old


class UserSets(unittest.TestCase):
    """Importing sets: strict validation (it is what keeps bad files away from the speaker)."""

    def setUp(self):
        import json
        from pathlib import Path
        from xsptune import tonesets
        self.ts, self.json, self.Path = tonesets, json, Path
        self.tmp = tempfile.TemporaryDirectory()
        self.old_home = os.environ.get("XSPTUNE_HOME")
        os.environ["XSPTUNE_HOME"] = os.path.join(self.tmp.name, "home")

    def tearDown(self):
        os.environ.pop("XSPTUNE_HOME")
        if self.old_home is not None:
            os.environ["XSPTUNE_HOME"] = self.old_home
        self.tmp.cleanup()

    def files(self, **extra):
        f = {"set.json": self.json.dumps({"format": 1, "name": "Mi set"}).encode(),
             "bt.mp3": fixtures.mp3(frames=self.ts.FRAMES["bt"]),
             "du.mp3": fixtures.mp3(frames=self.ts.FRAMES["du"])}
        f.update(extra)
        return f

    def problems(self, files):
        with self.assertRaises(self.ts.SetError) as cm:
            self.ts.validate(files)
        return " | ".join(cm.exception.problems)

    def test_valid_partial_set(self):
        manifest, found = self.ts.validate(self.files(**{"README.md": b"hi"}))
        self.assertEqual((manifest["name"], sorted(found)), ("Mi set", ["bt.mp3", "du.mp3"]))

    def test_rejects_what_does_not_fit(self):
        reservoir = bytearray(fixtures.mp3(frames=self.ts.FRAMES["du"]))
        reservoir[144 + 4] = 3
        bad_header = bytearray(fixtures.mp3(frames=self.ts.FRAMES["du"]))
        bad_header[2] = 0x50
        self.assertIn("must be exactly 41", self.problems(self.files(**{"bt.mp3": fixtures.mp3(frames=40)})))
        self.assertIn("bit reservoir", self.problems(self.files(**{"du.mp3": bytes(reservoir)})))
        self.assertIn("FF F3 48 C4", self.problems(self.files(**{"du.mp3": bytes(bad_header)})))
        self.assertIn("whole number", self.problems(self.files(**{"du.mp3": b"ID3" + b"\0" * 200})))
        self.assertIn("not a tone", self.problems(self.files(**{"ring.mp3": fixtures.mp3()})))
        self.assertIn("set.json is missing", self.problems({"bt.mp3": fixtures.mp3(frames=41)}))
        self.assertIn("\"name\"", self.problems(self.files(**{"set.json": b'{"format": 1, "name": ""}'})))

    def zip(self, entries):
        import zipfile
        path = os.path.join(self.tmp.name, "set.zip")
        with zipfile.ZipFile(path, "w") as z:
            for name, data in entries.items():
                z.writestr(name, data)
        return path

    def test_zip_paths(self):
        good = self.zip({f"mi-set/{k}": v for k, v in self.files().items()})
        self.assertEqual(sorted(self.ts.read_source(good)), ["bt.mp3", "du.mp3", "set.json"])
        evil = self.zip({"../../evil.mp3": b"x", "set.json": b"{}"})
        with self.assertRaises(self.ts.SetError):
            self.ts.read_source(evil)

    def folder(self, files, name="mi-set"):
        path = self.Path(self.tmp.name, name)
        path.mkdir()
        for k, v in files.items():
            (path / k).write_bytes(v)
        return path

    def test_folder_with_links_is_refused(self):
        secret = self.Path(self.tmp.name, "secret.txt")
        secret.write_bytes(b"private")
        path = self.folder(self.files())
        (path / "README.md").symlink_to(secret)
        with self.assertRaises(self.ts.SetError) as cm:
            self.ts.read_source(path)
        self.assertIn("links", str(cm.exception))

    def test_folder_file_size_limits(self):
        path = self.folder(self.files(**{"README.md": b"x" * self.ts.MAX_FILE}))      # exactly at the limit
        self.assertEqual(len(self.ts.read_source(path)["README.md"]), self.ts.MAX_FILE)
        (path / "README.md").write_bytes(b"x" * (self.ts.MAX_FILE + 1))
        with self.assertRaises(self.ts.SetError):
            self.ts.read_source(path)

    def test_folder_with_too_many_files(self):
        path = self.folder({f"f{i}.txt": b"" for i in range(self.ts.MAX_ENTRIES + 1)})
        with self.assertRaises(self.ts.SetError):
            self.ts.read_source(path)

    def test_zip_limits(self):
        at_limit = self.zip({**self.files(), "README.md": b"x" * self.ts.MAX_FILE})
        self.assertIn("README.md", self.ts.read_source(at_limit))
        over = self.zip({**self.files(), "README.md": b"x" * (self.ts.MAX_FILE + 1)})
        with self.assertRaises(self.ts.SetError):
            self.ts.read_source(over)
        many = self.zip({f"f{i}": b"" for i in range(4 * self.ts.MAX_ENTRIES + 1)})
        with self.assertRaises(self.ts.SetError):
            self.ts.read_source(many)
        with open(os.path.join(self.tmp.name, "bad.zip"), "wb") as f:
            f.write(b"not a zip")
        with self.assertRaises(self.ts.SetError):
            self.ts.read_source(os.path.join(self.tmp.name, "bad.zip"))

    def test_zip_symlink_member_is_refused(self):
        import zipfile
        path = os.path.join(self.tmp.name, "link.zip")
        with zipfile.ZipFile(path, "w") as z:
            for k, v in self.files().items():
                z.writestr(k, v)
            info = zipfile.ZipInfo("README.md")
            info.external_attr = (0o120777 << 16)
            z.writestr(info, "/etc/passwd")
        with self.assertRaises(self.ts.SetError):
            self.ts.read_source(path)

    def test_sets_folder_skips_links_outside(self):
        inbox = self.Path(self.tmp.name, "inbox")
        inbox.mkdir()
        outside = self.folder(self.files(), "outside")
        (inbox / "linked").symlink_to(outside, target_is_directory=True)
        old = os.environ.get("XSPTUNE_SETS")
        os.environ["XSPTUNE_SETS"] = str(inbox)
        try:
            self.assertEqual(self.ts.pending_imports(), [])
        finally:
            os.environ.pop("XSPTUNE_SETS")
            if old is not None:
                os.environ["XSPTUNE_SETS"] = old

    @POSIX
    def test_imported_sets_are_private(self):
        import stat
        key = self.ts.install(self.folder(self.files()))
        self.assertEqual(stat.S_IMODE(os.stat(self.ts.user_dir()).st_mode), 0o700)
        self.assertTrue(self.ts.sound(key, "bt.mp3"))
        self.assertIsNone(self.ts.sound(key, "../set.json"))

    def test_sets_folder_new_updated_invalid(self):
        inbox = self.Path(self.tmp.name, "inbox")
        os.environ["XSPTUNE_SETS"] = str(inbox)
        try:
            self.assertEqual(self.ts.pending_imports(), [])
            good, bad = inbox / "mi-set", inbox / "roto"
            for folder in (good, bad):
                folder.mkdir(parents=True)
                for name, data in self.files().items():
                    (folder / name).write_bytes(data)
            (bad / "bt.mp3").write_bytes(b"x" * 100)
            (good / "preview").mkdir()                           # previews are not part of the set
            (good / "preview" / "all.wav").write_bytes(b"RIFF")
            (inbox / "notes").mkdir()                            # folders without set.json are ignored
            status = {p["path"].name: p["status"] for p in self.ts.pending_imports()}
            self.assertEqual(status, {"mi-set": "new", "roto": "invalid"})
            self.ts.install(good)
            self.assertEqual({p["path"].name for p in self.ts.pending_imports()}, {"roto"})
            (good / "du.mp3").write_bytes(fixtures.mp3(frames=self.ts.FRAMES["du"], gain=120))
            status = {p["path"].name: p["status"] for p in self.ts.pending_imports()}
            self.assertEqual(status["mi-set"], "updated")
            self.ts.install(good, replace=True)
            (good / "set.json").write_text('{"format": 1, "name": "Mi set", "credits": "new credit"}')
            status = {p["path"].name: p["status"] for p in self.ts.pending_imports()}
            self.assertEqual(status["mi-set"], "updated")            # new credits are an update too
        finally:
            os.environ.pop("XSPTUNE_SETS")

    def test_credits_and_readme_travel_with_the_set(self):
        folder = self.Path(self.tmp.name, "credited")
        folder.mkdir()
        manifest = {"format": 1, "name": "Jazz", "author": "Fer", "credits": "Samples: X by Y, CC BY 4.0"}
        files = self.files(**{"set.json": self.json.dumps(manifest).encode(), "README.md": b"# Jazz"})
        for name, data in files.items():
            (folder / name).write_bytes(data)
        key = self.ts.install(folder)
        about = self.ts.info(key)
        self.assertEqual((about["author"], about["credits"], about["readme"].read_bytes()),
                         ("Fer", "Samples: X by Y, CC BY 4.0", b"# Jazz"))
        self.assertEqual(self.ts.info("soft"), {})
        too_long = self.files(**{"set.json": self.json.dumps({**manifest, "credits": "x" * 601}).encode()})
        self.assertIn("credits", self.problems(too_long))

    def test_install_replace_remove(self):
        folder = self.Path(self.tmp.name, "src")
        folder.mkdir()
        for name, data in self.files().items():
            (folder / name).write_bytes(data)
        key = self.ts.install(folder / "set.json")
        self.assertEqual(key, "user-mi-set")
        self.assertIn(key, self.ts.available())
        self.assertEqual((self.ts.title(key), self.ts.sound(key, "bt.mp3")), ("Mi set", self.files()["bt.mp3"]))
        self.assertIsNone(self.ts.sound(key, "power_on.mp3"))
        with self.assertRaises(FileExistsError):
            self.ts.install(folder)
        self.assertEqual(self.ts.install(folder, replace=True), key)
        self.ts.remove(key)
        self.assertNotIn(key, self.ts.available())
        with self.assertRaises(ValueError):
            self.ts.remove("soft")


class Config(unittest.TestCase):
    def test_parse_build_roundtrip(self):
        blob = fixtures.cfg_blob()
        self.assertEqual(cfgtool.build(cfgtool.parse(blob)), blob)

    def test_rename(self):
        img = FlashImage(fixtures.build(), fixtures.CHIP_KEY)
        items = cfgtool.parse(img.resource_bytes("cfg_tool.bin"))
        cfgtool.set_bt_name(items, "Parlante ñ")
        img.replace_resource("cfg_tool.bin", cfgtool.build(items))
        self.assertEqual(img.validate(), [])
        again = FlashImage(img.to_raw(), fixtures.CHIP_KEY)
        self.assertEqual(cfgtool.get_bt_name(cfgtool.parse(again.resource_bytes("cfg_tool.bin"))), "Parlante ñ")

    def test_rename_limits(self):
        items = cfgtool.parse(fixtures.cfg_blob())
        for bad in ("", "x" * 32, "a\nb"):
            with self.assertRaises(ValueError):
                cfgtool.set_bt_name(items, bad)

    def test_corrupt_check_byte(self):
        blob = bytearray(fixtures.cfg_blob())
        blob[4] ^= 0xFF
        with self.assertRaises(ValueError):
            cfgtool.parse(bytes(blob))


class Effects(unittest.TestCase):
    def test_read_and_set(self):
        blob = fixtures.eq_blob()
        self.assertEqual(effects.read_eq(blob, 0x2041)["global_gain_db"], -2.5)
        new = effects.set_eq(blob, 0x2041, global_gain=-8.5, band_gains={3: -2.0})
        eq = effects.read_eq(new, 0x2041)
        self.assertEqual(eq["global_gain_db"], -8.5)
        self.assertEqual(eq["bands"][3]["gain_db"], -2.0)

    def test_limits(self):
        blob = fixtures.eq_blob()
        for kw in ({"global_gain": 20}, {"band_gains": {0: 30}}, {"band_gains": {12: 0}}):
            with self.assertRaises(ValueError):
                effects.set_eq(blob, 0x2041, **kw)


class Filter(unittest.TestCase):
    def setUp(self):
        self.f = CommandFilter()

    def args(self, addr, n):
        return addr.to_bytes(4, "big") + n.to_bytes(2, "big")

    def test_always_refused(self):
        for cmd in (0xFB00, 0xFB02, 0xFC0D, 0xFC12, 0xFB31, 0x1234):
            with self.assertRaises(Refused):
                self.f.check(_cdb(cmd, self.args(0, 0)), 0)

    def test_writes_need_plan(self):
        with self.assertRaises(Refused):
            self.f.check(_cdb(ERASE_SECTOR, self.args(0xB6000, 0)), 0)
        self.f.writable = frozenset({0xB6000})
        self.f.check(_cdb(ERASE_SECTOR, self.args(0xB6000, 0)), 0)
        self.f.check(_cdb(WRITE_FLASH, self.args(0xB6E00, 512)), 512)
        for addr, n in ((0xB6F00, 512), (0xB7000, 512), (0x0, 512)):
            with self.assertRaises(Refused):
                self.f.check(_cdb(WRITE_FLASH, self.args(addr, n)), n)
        with self.assertRaises(Refused):
            self.f.check(_cdb(ERASE_SECTOR, self.args(0xB6100, 0)), 0)

    def test_ram_window(self):
        with self.assertRaises(Refused):
            self.f.check(_cdb(WRITE_MEMORY, self.args(0x120000, 512)), 512)
        self.f.ram_window = (0x120000, 0x121000)
        self.f.check(_cdb(WRITE_MEMORY, self.args(0x120E00, 512)), 512)
        with self.assertRaises(Refused):
            self.f.check(_cdb(WRITE_MEMORY, self.args(0x120F00, 512)), 512)


class Workspace(unittest.TestCase):
    def test_stage_and_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["XSPTUNE_HOME"] = tmp
            from xsptune.workspace import Device
            raw = fixtures.build()
            dev = Device.open_or_create(0x856014, fixtures.CHIP_KEY, len(raw))
            dev.add_backup(raw)
            img = dev.working()
            tones.set_level(img, dev.image("original"), -6)
            dev.stage(img)
            self.assertTrue(dev.has_pending())
            pend = (dev.path / "pending.bin").read_bytes()
            dev.commit({s: pend[s:s + 0x1000] for s in changed_sectors(raw, pend)}, raw)
            self.assertFalse(dev.has_pending())
            self.assertEqual((dev.path / "current.bin").read_bytes(), pend)


if __name__ == "__main__":
    unittest.main()
