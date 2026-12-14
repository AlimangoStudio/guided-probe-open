"""CAD geometry checks for inert mockups; do not establish component fit."""
import unittest
from panel_variants import dummy_knob


class PanelGeometryTests(unittest.TestCase):
    def test_dummy_knob_has_one_valid_solid_and_rests_on_print_plane(self):
        knob = dummy_knob()
        self.assertTrue(knob.val().isValid())
        self.assertEqual(len(knob.solids().vals()), 1)
        bounds = knob.val().BoundingBox()
        self.assertAlmostEqual(bounds.zmin, 0, places=6)
        self.assertAlmostEqual(bounds.zlen, 15, places=6)
        self.assertAlmostEqual(bounds.xlen, 20, places=6)
        self.assertAlmostEqual(bounds.ylen, 20, places=6)


if __name__ == '__main__':
    unittest.main()
