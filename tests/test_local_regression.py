"""Optional regression tests against real backups. Skipped unless these variables point to images:

    XSPTUNE_REAL_ORIGINAL   factory backup (raw, 1 MiB)
    XSPTUNE_REAL_KEY        chip key (hex), e.g. 1a2b
    XSPTUNE_REAL_EXPECTED   optional: raw backup taken after `xsptune tones -12` was applied

Real images must never be committed (see .gitignore).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from xsptune import cfgtool, effects, tones  # noqa: E402
from xsptune.image import FlashImage  # noqa: E402

ORIG, KEY, EXPECTED = (os.environ.get(k) for k in ("XSPTUNE_REAL_ORIGINAL", "XSPTUNE_REAL_KEY", "XSPTUNE_REAL_EXPECTED"))


@unittest.skipUnless(ORIG and KEY, "real backups not provided")
class RealDevice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = open(ORIG, "rb").read()
        cls.img = FlashImage(cls.raw, int(KEY, 16))

    def test_parse_everything(self):
        self.assertEqual(self.img.validate(), [])
        self.assertEqual(self.img.to_raw(), self.raw)
        items = cfgtool.parse(self.img.resource_bytes("cfg_tool.bin"))
        self.assertEqual(cfgtool.build(items), self.img.resource_bytes("cfg_tool.bin"))
        self.assertTrue(effects.records(self.img.resource_bytes("eq_cfg_hw.bin")))

    @unittest.skipUnless(EXPECTED, "no post-change backup provided")
    def test_tones_minus_12_matches_device(self):
        work = self.img.copy()
        tones.set_level(work, self.img, -12)
        expected = open(EXPECTED, "rb").read()
        lay = work.layout
        start = lay.tone_dir.address & ~0xFFF
        end = lay.resource("eq_cfg_hw.bin").address + lay.resource("eq_cfg_hw.bin").size
        self.assertEqual(work.to_raw()[start:end], expected[start:end])


if __name__ == "__main__":
    unittest.main()
