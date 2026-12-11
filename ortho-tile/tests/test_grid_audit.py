import unittest

import numpy as np

from scripts.grid_audit import GridSpec, audit_grid
from scripts.ortho_tile_pipeline import audit_tile


SIZE = 512
PITCH = 64


def joint_grid(phase=0.5):
    coordinate = np.arange(SIZE)
    line = (coordinate - phase * PITCH + 2) % PITCH < 4
    return np.where(line[:, None] | line[None, :], 76.0, 172.0)


def opening_grid(x_centers, y_centers):
    coordinate = np.arange(SIZE)
    x_dark = (np.abs(coordinate[:, None] - x_centers) < 20).any(axis=1)
    y_dark = (np.abs(coordinate[:, None] - y_centers) < 20).any(axis=1)
    return np.where(y_dark[:, None] & x_dark[None, :], 65.0, 172.0)


class GridAuditTests(unittest.TestCase):
    def test_joint_on_boundary_is_counted_once(self):
        metrics = audit_grid(joint_grid(phase=0), GridSpec("joints", 8, 8, 0, 0))
        self.assertEqual(metrics["verdict"], "PASS")
        self.assertEqual(metrics["axes"]["x"]["detected_count"], 8)

    def test_short_joint_break_fails_with_correct_count_and_pitch(self):
        joint = joint_grid()
        joint[52:76, 30:34] = 172
        metrics = audit_grid(joint, GridSpec("joints", 8, 8))
        self.assertEqual(metrics["failures"], ["x.continuity"])

    def test_joints_that_shift_in_opposite_directions_at_the_wrap_fail(self):
        joint = joint_grid()
        joint[:12, 30:34] = joint[-12:, 30:34] = 172
        joint[:12, 26:30] = joint[-12:, 34:38] = 76
        metrics = audit_grid(joint, GridSpec("joints", 8, 8))
        self.assertEqual(metrics["failures"], ["x.edge_continuity"])

    def test_translated_grid_fails_declared_crop_phase(self):
        joint = np.roll(joint_grid(), 11, axis=1)
        metrics = audit_grid(joint, GridSpec("joints", 8, 8))
        self.assertEqual(metrics["failures"], ["x.crop_phase"])

    def test_openings_with_an_overwide_border_fail_wrap_spacing(self):
        centers = np.arange(8) * PITCH + PITCH / 2
        good = opening_grid(centers, centers)
        bad = opening_grid(np.arange(8) * 60 + 46, centers)
        spec = GridSpec("openings", 8, 8)
        self.assertEqual(audit_grid(good, spec)["verdict"], "PASS")
        metrics = audit_grid(bad, spec)
        self.assertEqual(metrics["axes"]["x"]["detected_count"], 8)
        self.assertAlmostEqual(metrics["axes"]["x"]["wrap_pitch_px"], 92, delta=1)
        self.assertIn("x.wrap_phase", metrics["failures"])

    def test_opening_rims_are_checked_locally(self):
        centers = np.arange(8) * PITCH + PITCH / 2
        grid = opening_grid(centers, centers)
        grid[27:37, 49:79] = 65
        metrics = audit_grid(grid, GridSpec("openings", 8, 8))
        self.assertIn("x.continuity", metrics["failures"])
        self.assertEqual(metrics["axes"]["x"]["detected_count"], 8)

    def test_geometry_failure_overrides_a_photometric_pass(self):
        rng = np.random.default_rng(42)
        luma = np.roll(joint_grid(), 12, axis=1) + rng.normal(0, 9, (SIZE, SIZE))
        rgb = np.repeat(luma[..., None], 3, axis=-1)
        legacy = audit_tile(rgb)
        metrics = audit_tile(rgb, GridSpec("joints", 8, 8))
        self.assertEqual(legacy["verdict"], "PASS")
        self.assertEqual(metrics["photometric_verdict"], "PASS")
        self.assertEqual(metrics["verdict"], "FAIL")


if __name__ == "__main__":
    unittest.main()
