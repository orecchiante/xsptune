import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from xsptune import eqcurve  # noqa: E402


def band(kind, f, g, q=1.0, enabled=True):
    return {"band": 0, "enabled": enabled, "type": kind, "freq_hz": f, "gain_db": g, "q": q}


class Curve(unittest.TestCase):
    def test_peak_reaches_its_gain_at_its_frequency(self):
        self.assertAlmostEqual(eqcurve.band_response(band("peak", 1000, 6.0), [1000])[0], 6.0, places=3)
        far = eqcurve.band_response(band("peak", 1000, 6.0), [20, 18000])
        self.assertTrue(all(abs(v) < 0.5 for v in far))

    def test_shelves(self):
        low = eqcurve.band_response(band("lowshelf", 200, -6.0, 0.7), [20, 10000])
        self.assertAlmostEqual(low[0], -6.0, delta=0.3)
        self.assertAlmostEqual(low[1], 0.0, delta=0.3)
        high = eqcurve.band_response(band("highshelf", 4000, 4.0, 0.7), [30, 19000])
        self.assertAlmostEqual(high[0], 0.0, delta=0.3)
        self.assertAlmostEqual(high[1], 4.0, delta=0.5)

    def test_disabled_and_unknown_bands_are_flat(self):
        self.assertEqual(eqcurve.band_response(band("peak", 1000, 6.0, enabled=False), [1000]), [0.0])
        self.assertEqual(eqcurve.band_response(band("highpass_adv", 1000, 2.0), [1000]), [0.0])

    def test_module_and_chain_add_up(self):
        m = {"global_gain_db": -2.0, "bands": [band("peak", 1000, 6.0)]}
        self.assertAlmostEqual(eqcurve.module_response(m, [1000])[0], 4.0, places=3)
        self.assertAlmostEqual(eqcurve.chain_response([m, m], [1000])[0], 8.0, places=3)

    def test_log_frequencies(self):
        f = eqcurve.log_frequencies(3, 20, 20000)
        self.assertAlmostEqual(f[1], 632.456, places=2)


if __name__ == "__main__":
    unittest.main()
