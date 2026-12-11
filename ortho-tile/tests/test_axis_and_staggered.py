import unittest

import numpy as np

from scripts.grid_audit import GridSpec, audit_grid
from scripts.ortho_tile_pipeline import audit_tile, fuse_single_edit, heal_single_wrap


def staggered_courses(labels):
    pitch = 64
    y, x = np.indices((len(labels) * pitch, 4 * pitch))
    phases = np.asarray(labels)[y // pitch] * (pitch // 2)
    joints = ((y + 2) % pitch < 4) | ((x - phases + 2) % pitch < 4)
    return np.where(joints, 72.0, 172.0)


class StaggeredAuditTests(unittest.TestCase):
    def test_even_courses_close_with_half_pitch(self):
        spec = GridSpec("staggered", 4, 6, 0, 0)
        metrics = audit_grid(staggered_courses((0, 1, 0, 1, 0, 1)), spec)
        self.assertEqual(metrics["verdict"], "PASS")
        self.assertEqual([row["label"] for row in metrics["courses"]], list("ABABAB"))
        self.assertAlmostEqual(metrics["wrap_offset_px"], 32, delta=1)

    def test_odd_courses_work_for_x_but_not_y_wrap(self):
        spec = GridSpec("staggered", 4, 5, 0, 0)
        luma = staggered_courses((0, 1, 0, 1, 0))
        x = audit_grid(luma, spec, "x")
        self.assertEqual(x["verdict"], "PASS")
        self.assertIsNone(x["wrap_offset_px"])
        self.assertIn("y.wrap_order", audit_grid(luma, spec)["failures"])

    def test_repeated_course_phase_fails_half_offset(self):
        spec = GridSpec("staggered", 4, 6, 0, 0)
        metrics = audit_grid(staggered_courses((0, 1, 1, 1, 0, 1)), spec)
        self.assertIn("row_3.phase", metrics["failures"])
        self.assertIn("half_offset", metrics["failures"])

    def test_incorrect_first_last_phase_fails_even_course_count(self):
        spec = GridSpec("staggered", 4, 6, 0, 0)
        metrics = audit_grid(staggered_courses((0, 1, 0, 1, 0, 0)), spec)
        self.assertIn("y.wrap_order", metrics["failures"])
        self.assertIn("y.wrap_half_offset", metrics["failures"])

    def test_x_wrap_requires_horizontal_course_edges_to_meet(self):
        spec = GridSpec("staggered", 4, 6, 0, 0)
        luma = staggered_courses((0, 1, 0, 1, 0, 1))
        luma[:, -12:] = np.roll(luma[:, -12:], 7, axis=0)
        self.assertIn("x.course_edge_alignment", audit_grid(luma, spec)["failures"])


class SingleAxisTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(39)
        luma = np.linspace(70, 160, 204)[:, None] + rng.normal(0, 6, (204, 256))
        self.rgb = np.repeat(luma[..., None], 3, axis=-1).astype(np.float32)

    def test_audit_excludes_non_repeating_axis_from_verdict(self):
        for axis, rgb in (("x", self.rgb), ("y", self.rgb.transpose(1, 0, 2))):
            with self.subTest(axis=axis):
                self.assertEqual(audit_tile(rgb)["verdict"], "FAIL")
                metrics = audit_tile(rgb, axis=axis)
                self.assertEqual(metrics["axis"], axis)
                self.assertEqual(metrics["verdict"], "PASS")

    def test_offline_stays_in_selected_edge_bands(self):
        for axis, rgb, dim in (("x", self.rgb, 1), ("y", self.rgb, 0)):
            with self.subTest(axis=axis):
                healed = heal_single_wrap(rgb, axis, 8)
                self.assertEqual(healed.shape, rgb.shape)
                original_lines = np.moveaxis(rgb, dim, 0)
                healed_lines = np.moveaxis(healed, dim, 0)
                np.testing.assert_array_equal(healed_lines[8:-8], original_lines[8:-8])
                self.assertFalse(np.array_equal(healed_lines[0], original_lines[0]))

    def test_fusion_locks_pixels_outside_target_band(self):
        for axis, dim in (("x", 1), ("y", 0)):
            with self.subTest(axis=axis):
                center = self.rgb.shape[dim] // 2
                rolled = np.roll(self.rgb, center, axis=dim)
                edit = np.roll(heal_single_wrap(self.rgb, axis, 8), center, axis=dim)
                healed, _ = fuse_single_edit(rolled, edit, axis, 0.08, 0.03)
                band = round(self.rgb.shape[dim] * 0.08)
                np.testing.assert_array_equal(
                    np.moveaxis(healed, dim, 0)[band:-band],
                    np.moveaxis(self.rgb, dim, 0)[band:-band],
                )


if __name__ == "__main__":
    unittest.main()
