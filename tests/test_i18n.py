import json
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from xsptune import i18n  # noqa: E402

PLACEHOLDER = re.compile(r"\{[^}]*\}")
PACKAGE = os.path.dirname(os.path.abspath(i18n.__file__))         # the tested copy: source tree or installed
HAS_SOURCE = os.path.isdir(os.path.join(ROOT, "src", "xsptune"))


class Catalogs(unittest.TestCase):
    @unittest.skipUnless(HAS_SOURCE, "needs the source tree (tools/i18n_extract.py scans src/)")
    def test_catalogs_complete_and_current(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "i18n_extract.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_placeholders_match(self):
        folder = os.path.join(PACKAGE, "locales")
        for name in os.listdir(folder):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                data = json.load(f)
            for src, dst in data.items():
                if dst:
                    self.assertEqual(sorted(PLACEHOLDER.findall(src)), sorted(PLACEHOLDER.findall(dst)), f"{name}: {src!r}")

    def test_language_selection(self):
        os.environ["XSPTUNE_LANG"] = "es_CL.UTF-8"
        i18n.reload()
        self.assertEqual(i18n.language(), "es")
        self.assertEqual(i18n._("Pending changes:"), "Cambios pendientes:")
        os.environ["XSPTUNE_LANG"] = "xx"                # unknown: falls back to the system language…
        old_system, old_saved = i18n._system_language, i18n.saved_language
        i18n._system_language = lambda: "en_US.UTF-8"      # …which the test fixes (this Mac may be in Spanish)
        i18n.saved_language = lambda: None
        try:
            i18n.reload()
            self.assertEqual(i18n.resolve(), ("en", "system"))
            self.assertEqual(i18n._("Pending changes:"), "Pending changes:")
        finally:
            i18n._system_language, i18n.saved_language = old_system, old_saved
        os.environ["XSPTUNE_LANG"] = "en"
        i18n.reload()

    def test_every_catalog_has_a_name(self):
        for code in i18n.available():
            self.assertIn(code, i18n.NAMES)

    def test_saved_setting_and_override(self):
        import tempfile
        old = {k: os.environ.pop(k, None) for k in ("XSPTUNE_LANG", "XSPTUNE_HOME")}
        try:
            with tempfile.TemporaryDirectory() as tmp:
                os.environ["XSPTUNE_HOME"] = tmp
                i18n.save_language("fr")
                self.assertEqual(i18n.resolve(), ("fr", "saved"))
                i18n.set_language("es")
                self.assertEqual(i18n.resolve(), ("es", "option"))
                i18n.set_language(None)
                i18n.save_language(None)
                self.assertNotEqual(i18n.resolve()[1], "saved")
                self.assertEqual(i18n.match("zh-Hans-CN"), "zh")
        finally:
            for k, v in old.items():
                os.environ.pop(k, None)
                if v is not None:
                    os.environ[k] = v
            i18n.reload()


if __name__ == "__main__":
    unittest.main()
