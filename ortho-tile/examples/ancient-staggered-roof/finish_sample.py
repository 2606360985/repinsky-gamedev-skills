"""Close and verify the already aligned running-bond roof sample."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

FOLDER = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER.parents[1]))

from scripts.grid_audit import _centers, _distance, _signal
from scripts.ortho_tile_pipeline import audit_tile, load_rgb, rgb_to_ycbcr, save_rgb, _load_font


def close_wrap(rgb, axis, band):
    """Apply a tapered endpoint correction without moving tiles or joints."""
    image = np.moveaxis(rgb.copy(), axis, 0)
    difference = image[-1] - image[0]
    shifts = [np.roll(difference, offset, axis=0) for offset in range(-2, 3)]
    correction = np.average(shifts, axis=0, weights=[1, 2, 3, 2, 1]).astype(np.float32) / 2
    t = np.linspace(1, 0, band, dtype=np.float32)
    taper = (t * t * (3 - 2 * t))[:, None, None]
    image[:band] += taper * correction
    image[-band:] -= taper[::-1] * correction
    return np.clip(np.moveaxis(image, 0, axis), 0, 255)


def measure_courses(rgb):
    luma = rgb_to_ycbcr(rgb)[:, :, 0]
    height, width = luma.shape
    x_pitch, y_pitch = width / 4, height / 6
    horizontal = _signal(luma.mean(axis=1), "joints", y_pitch)
    boundaries = _centers(horizontal, max(4, 0.45 * np.percentile(horizontal, 98)), 2, y_pitch / 5)
    pitches = np.diff(np.r_[boundaries, boundaries[0] + height]) if boundaries.size else np.array([])
    coordinates = np.arange(width) + 0.5
    phases, joint_rows, weakest_joints = [], [], []

    for row in range(6):
        targets = (np.arange(4) + (0.5 if row % 2 else 0)) * x_pitch
        offset = _distance(coordinates[None, :], targets[:, None], width)
        windows = np.abs(offset) <= 0.10 * x_pitch
        row_picks, strengths = [], []
        for position in (0.3, 0.5, 0.7):
            center = round((row + position) * y_pitch)
            radius = round(y_pitch * 0.076)
            signal = _signal(luma[center - radius : center + radius + 1].mean(axis=0), "joints", x_pitch)
            picked = np.argmax(np.where(windows, signal, -np.inf), axis=1)
            row_picks.append(picked)
            strengths.append(signal[picked])
        center_offsets = offset[np.arange(4), row_picks[1]]
        phases.append((targets[0] + np.median(center_offsets)) % x_pitch)
        joint_rows.append(coordinates[row_picks[1]].tolist())
        weakest_joints.append(round(float(np.min(strengths)), 2))

    offsets = np.abs(_distance(np.roll(phases, -1), np.array(phases), x_pitch))
    valid = (
        len(boundaries) == 6 and np.all(np.abs(pitches - y_pitch) <= 0.10 * y_pitch)
        and min(weakest_joints) >= 10 and np.all(np.abs(offsets - x_pitch / 2) <= 0.05 * x_pitch)
    )
    return {
        "verdict": "PASS" if valid else "FAIL",
        "horizontal_boundaries_px": boundaries.tolist(),
        "vertical_intervals_including_wrap_px": pitches.tolist(),
        "joint_x_at_each_course_center_px": joint_rows,
        "minimum_sampled_joint_contrast_by_course": weakest_joints,
        "adjacent_course_offsets_including_B_to_A_px": offsets.tolist(),
    }


def compare_tiling(raw_path, final_path, raw_metrics, final_metrics):
    size, pad, header = 320, 24, 80
    panel = size * 3
    canvas = Image.new("RGB", (panel * 2 + pad * 3, panel + pad + header), "#151a20")
    draw = ImageDraw.Draw(canvas)
    cases = (("Generated base", raw_path, raw_metrics), ("Final tile", final_path, final_metrics))
    for index, (label, path, metrics) in enumerate(cases):
        x = pad + index * (panel + pad)
        draw.text((x, 17), f"{label}  /  3 x 3", font=_load_font(27), fill="#eef1f5")
        score = f"Seam jumps  X {metrics['seam_ratio_x']:.3f}   Y {metrics['seam_ratio_y']:.3f}"
        draw.text((x, 52), score, font=_load_font(17), fill="#b7c4d4")
        with Image.open(path) as tile:
            preview = tile.resize((size, size), Image.Resampling.LANCZOS)
        for row in range(3):
            for col in range(3):
                canvas.paste(preview, (x + col * size, header + row * size))
    canvas.save(FOLDER / "tiling_comparison_3x3.jpg", quality=94, subsampling=0)


def main():
    raw_path = FOLDER / "direct" / "tile.png"
    final_path = FOLDER / "ancient_gray_roof_tile.png"
    raw = load_rgb(raw_path)
    save_rgb(close_wrap(close_wrap(raw, axis=0, band=6), axis=1, band=8), final_path)
    final = load_rgb(final_path)
    raw_metrics, final_metrics = audit_tile(raw), audit_tile(final)
    report = {
        "raw_courses": measure_courses(raw),
        "mode_a_courses": measure_courses(load_rgb(FOLDER / "mode_a" / "tile.png")),
        "mode_b_courses": measure_courses(load_rgb(FOLDER / "mode_b" / "tile.png")),
        "final_courses": measure_courses(final),
        "horizontal_only_control": audit_tile(final[:842]),
    }
    (FOLDER / "course_checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    compare_tiling(raw_path, final_path, raw_metrics, final_metrics)
    if final_metrics["verdict"] != "PASS" or report["final_courses"]["verdict"] != "PASS":
        raise SystemExit("Final roof tile failed numerical or course checks.")


if __name__ == "__main__":
    main()
