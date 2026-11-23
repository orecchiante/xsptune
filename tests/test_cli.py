import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))

import fixtures  # noqa: E402
from fake_loader import FakeLoader  # noqa: E402
from xsptune import cli  # noqa: E402
from xsptune.cli import common  # noqa: E402


class CliFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["XSPTUNE_HOME"] = self.tmp.name
        self.raw = fixtures.build()
        self.port = FakeLoader(self.raw, fixtures.CHIP_KEY)
        self.port.close = lambda: None
        os.environ["XSPTUNE_LANG"] = "en"
        from xsptune import i18n
        i18n.reload()
        patches = [mock.patch.object(common, "open_port", lambda args: self.port),
                   mock.patch.object(common, "ensure_maintenance", lambda args: None)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try:
                rc = cli.main(list(argv))
            except SystemExit as exc:
                rc = exc.code
        return rc, buf.getvalue()

    def test_full_flow(self):
        rc, text = self.run_cli("backup")
        self.assertIn("factory reference", text)
        rc, text = self.run_cli("tones", "-6")
        self.assertIn("Staged", text)
        rc, text = self.run_cli("name", "Desk")
        rc, text = self.run_cli("plan")
        self.assertIn("Bluetooth name", text)
        self.assertIn("beep.mp3", text)
        rc, text = self.run_cli("apply", "--yes")
        self.assertIn("All changes written and verified", text)
        rc, text = self.run_cli()
        self.assertIn("Pending: no changes", text)
        rc, text = self.run_cli("reset", "all")
        rc, text = self.run_cli("apply", "--yes")
        self.assertEqual(bytes(self.port.flash), self.raw)

    def test_apply_explains_mismatch(self):
        self.run_cli("backup")
        self.run_cli("tones", "-6")
        self.port.flash[0x10100] ^= 0x01
        rc, text = self.run_cli("apply", "--yes")
        self.assertIn("changed since your last backup", str(rc))

    def test_nothing_pending_is_explained(self):
        self.run_cli("backup")
        rc, _ = self.run_cli("apply", "--yes")
        self.assertIn("Nothing to apply", str(rc))


if __name__ == "__main__":
    unittest.main()
