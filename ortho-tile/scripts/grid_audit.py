"""Geometry checks for aligned grids and half-offset horizontal courses."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class GridSpec:
    feature: str
    columns: int
    rows: int
    phase_x: float = 0.5
    phase_y: float = 0.5


PITCH_TOLERANCE = 0.10
WRAP_TOLERANCE = 0.08
PHASE_TOLERANCE = 0.10
TRACK_TOLERANCE = 0.08


def _distance(a, b, period):
    """Signed shortest distance on the periodic axis."""
    return (a - b + period / 2) % period - period / 2


def _shift(profile, offset, wrap):
    if wrap:
        return np.roll(profile, offset)
    return profile[np.clip(np.arange(profile.size) - offset, 0, profile.size - 1)]


def _smooth(profile, radius, wrap=True):
    return np.mean([_shift(profile, offset, wrap) for offset in range(-radius, radius + 1)], axis=0)


def _signal(profile, feature, pitch, wrap=True):
    smoothed = _smooth(profile, max(1, round(pitch * 0.012)), wrap)
    if feature == "openings":
        return -smoothed
    shoulder = max(2, round(pitch * 0.12))
    return (_shift(smoothed, shoulder, wrap) + _shift(smoothed, -shoulder, wrap)) / 2 - smoothed


def _centers(signal, threshold, width_min, width_max):
    mask = signal >= threshold
    starts = np.flatnonzero(mask & ~np.roll(mask, 1))
    ends = np.flatnonzero(~mask & np.roll(mask, 1))
    # Pair the run at the end with its continuation at pixel zero.
    if starts.size and ends[0] < starts[0]:
        ends = np.roll(ends, -1)
    widths = (ends - starts) % mask.size
    valid = (widths >= width_min) & (widths <= width_max)
    return np.sort((starts[valid] + widths[valid] / 2) % mask.size)


def _global_axis(luma, feature, count, phase):
    length = luma.shape[1]
    pitch = length / count
    signal = _signal(luma.mean(axis=0), feature, pitch)
    if feature == "openings":
        low, high = np.percentile(signal, (10, 90))
        threshold = (low + high) / 2
        contrast = high - low
        width_min, width_max = 0.15 * pitch, 0.93 * pitch
    else:
        contrast = float(np.percentile(signal, 98))
        threshold = max(4.0, 0.45 * contrast)
        width_min, width_max = max(1, round(0.015 * pitch)), 0.22 * pitch

    # A faint or unmeasurable pattern must never certify the grid.
    centers = _centers(signal, threshold, width_min, width_max) if contrast >= 4 else np.array([])
    expected = (np.arange(count) + phase) * pitch
    phase_error = np.abs(_distance(centers, phase * pitch, pitch))
    spacing = np.diff(centers)
    wrap = length + centers[0] - centers[-1] if centers.size else None
    slot_count = np.unique(np.rint((centers - phase * pitch) / pitch).astype(int) % count).size
    failures = []
    if centers.size != count or slot_count != count:
        failures.append("feature_count")
    max_pitch_error = float(np.max(np.abs(spacing - pitch))) / pitch if spacing.size else None
    if max_pitch_error is not None and max_pitch_error > PITCH_TOLERANCE:
        failures.append("pitch")
    if wrap is not None and abs(wrap - pitch) / pitch > WRAP_TOLERANCE:
        failures.append("wrap_phase")
    if phase_error.size and float(np.max(phase_error)) / pitch > PHASE_TOLERANCE:
        failures.append("crop_phase")
    metrics = {
        "expected_count": count,
        "detected_count": int(centers.size),
        "expected_pitch_px": round(pitch, 3),
        "centers_px": np.round(centers, 3).tolist(),
        "max_pitch_error_ratio": round(max_pitch_error, 4) if max_pitch_error is not None else None,
        "wrap_pitch_px": round(wrap, 3) if wrap is not None else None,
        "max_phase_error_ratio": round(float(np.max(phase_error)) / pitch, 4) if phase_error.size else None,
        "failures": failures,
    }
    if centers.size == count and slot_count == count:
        # Track each detected feature against its own center, after checking crop phase.
        reference = centers
    else:
        reference = expected
    return metrics, reference, contrast


def _joint_support(profile, centers, pitch, contrast):
    signal = _signal(profile, "joints", pitch)
    offsets = np.arange(-round(0.36 * pitch), round(0.36 * pitch) + 1)
    samples = signal[(centers.astype(int)[:, None] + offsets) % signal.size]
    peak_index = samples.argmax(axis=1)
    peaks = samples[np.arange(centers.size), peak_index]
    far_from_peak = np.abs(offsets - offsets[peak_index, None]) > max(2, 0.08 * pitch)
    duplicate = np.any(far_from_peak & (samples > np.maximum(0.72 * peaks, 0.65 * contrast)[:, None]), axis=1)
    displacement = offsets[peak_index]
    centered = np.abs(displacement) <= max(2, pitch * TRACK_TOLERANCE)
    supported = centered & (peaks >= max(4, 0.28 * contrast)) & ~duplicate
    return supported, displacement


def _opening_support(profile, centers, pitch):
    # Use the local concrete and recess tones. Different cavities contain
    # dark earth, light minerals, weeds, or reflective standing water.
    signal = -_smooth(profile, max(1, round(pitch * 0.04)))
    radius = int(0.50 * pitch)
    offsets = np.arange(-radius, radius + 1)
    samples = signal[(centers.astype(int)[:, None] + offsets) % signal.size]
    low, high = np.percentile(samples, (10, 90), axis=1)
    mask = samples >= (low + 0.30 * (high - low))[:, None]
    support = []
    for row, contrast in zip(mask, high - low):
        runs = np.flatnonzero(np.diff(row.astype(np.int8), prepend=0, append=0)).reshape(-1, 2)
        runs = runs[np.diff(runs, axis=1).ravel() >= 0.08 * pitch]
        if contrast < 7 or not runs.size:
            support.append(False)
        else:
            # Use the outside rims. Bright leaves or reflected sky inside a
            # recess can split its dark run without breaking either rim.
            left, right = runs[0, 0], runs[-1, 1]
            offset = (left + right - 1) / 2 - radius
            support.append(
                left > 0 and right < row.size
                and 0.22 * pitch <= right - left <= 0.92 * pitch
                and row[left:right].mean() >= 0.55
                and abs(offset) <= max(2, TRACK_TOLERANCE * pitch)
            )
    return support


def _track_axis(luma, feature, metrics, reference, contrast, tangent, tangent_pitch, wrap_tangent=True):
    height, length = luma.shape
    pitch = length / metrics["expected_count"]
    stride = tangent_pitch / 16
    samples = np.floor(np.arange(stride / 2, height, stride)).astype(int)
    half_width = max(0, int(tangent_pitch * 0.027))
    tangent_offsets = samples[:, None] + 0.5 - tangent
    if wrap_tangent:
        tangent_offsets = _distance(tangent_offsets, 0, height)
    tangent_distance = np.min(np.abs(tangent_offsets), axis=1)
    if feature == "openings":
        usable = tangent_distance <= tangent_pitch * 0.23
    else:
        usable = tangent_distance >= tangent_pitch * 0.07
    probes = np.flatnonzero(usable)
    invalid = np.zeros((samples.size, reference.size), dtype=bool)
    offsets = np.zeros_like(invalid, dtype=int)
    for index in probes:
        rows = samples[index] + np.arange(-half_width, half_width + 1)
        rows = rows % height if wrap_tangent else rows.clip(0, height - 1)
        profile = luma[rows].mean(axis=0)
        if feature == "openings":
            supported = _opening_support(profile, reference, pitch)
        else:
            supported, offsets[index] = _joint_support(profile, reference, pitch, contrast)
        invalid[index] = np.logical_not(supported)

    # Consecutive unsupported probes, including at the wrap, indicate a local
    # break, split, or displacement. One isolated probe tolerates a small chip.
    adjacent = invalid & np.roll(invalid, -1, axis=0)
    if not wrap_tangent:
        adjacent[-1] = False
    sample_index, feature_index = np.nonzero(adjacent)
    wrap_offset = None
    if wrap_tangent and feature == "joints" and probes.size >= 2:
        first, last = probes[0], probes[-1]
        wrap_offset = int(np.max(np.abs(offsets[first] - offsets[last])))
        if invalid[[first, last]].any() or wrap_offset > max(2, pitch * TRACK_TOLERANCE):
            metrics["failures"].append("edge_continuity")
    metrics["continuity"] = {
        "sampled_tracks": int(np.count_nonzero(usable) * reference.size),
        "unsupported_tracks": int(np.count_nonzero(invalid)),
        "adjacent_unsupported_pairs": int(sample_index.size),
        "max_joint_wrap_offset_px": wrap_offset,
        "breaks": [
            {"feature_px": round(float(reference[track]), 2), "along_px": int(samples[probe])}
            for probe, track in zip(sample_index[:12], feature_index[:12])
        ],
    }
    if sample_index.size or not usable.any():
        metrics["failures"].append("continuity")


def _staggered_row(luma, start, height, spec, axis):
    length, width = luma.shape
    pitch = width / spec.columns
    phases = (spec.phase_x, (spec.phase_x + 0.5) % 1)
    radius = max(1, round(height * 0.07))
    row_signals = []
    for position in (0.22, 0.36, 0.50, 0.64, 0.78):
        center = round(start + position * height)
        indices = center + np.arange(-radius, radius + 1)
        indices = indices % length if "y" in axis else indices.clip(0, length - 1)
        row_signals.append(_signal(luma[indices].mean(axis=0), "joints", pitch, "x" in axis))

    row_signals = np.asarray(row_signals)
    window = np.arange(-int(np.ceil(0.12 * pitch)), int(np.ceil(0.12 * pitch)) + 1)
    candidates = []
    for label, phase in zip("AB", phases):
        expected = (np.arange(spec.columns) + phase) * pitch
        if "x" not in axis:
            expected = expected[(expected >= 0.18 * pitch) & (expected <= width - 0.18 * pitch)]
        columns = expected.astype(int)[:, None] + window
        offsets = columns + 0.5 - expected[:, None]
        signal = np.where(np.abs(offsets) <= 0.12 * pitch, row_signals[:, columns % width], -np.inf)
        indices = np.argmax(signal, axis=2)
        strengths = np.take_along_axis(signal, indices[..., None], axis=2)[..., 0]
        picks = np.take_along_axis(offsets[None, :, :], indices[..., None], axis=2)[..., 0]
        candidates.append((label, phase, expected, picks, strengths))

    samples = np.concatenate([candidate[4].ravel() for candidate in candidates])
    contrast = max(5, 0.50 * np.percentile(samples, 85)) if samples.size else 5
    coverage = [np.mean(c[4] >= contrast) if c[4].size else 0 for c in candidates]
    winner = int(np.argmax(coverage))
    label, phase, expected, picks, strengths = candidates[winner]
    if not expected.size:
        return dict(phase=None, label=None, joints_px=[], failures=["unmeasurable_joints"])
    phase_px = float((phase * pitch + np.median(picks)) % pitch)
    centers = expected + picks[len(row_signals) // 2]
    intervals = np.diff(centers)
    wrap_pitch = width + centers[0] - centers[-1] if "x" in axis else None
    reasons = []
    if np.any(strengths < contrast) or np.any(np.abs(picks) > max(2, TRACK_TOLERANCE * pitch)):
        reasons.append("joint_continuity")
    if coverage[1 - winner] >= 0.8:
        reasons.append("ambiguous_phase")
    if np.any(np.abs(intervals - pitch) > PITCH_TOLERANCE * pitch):
        reasons.append("joint_pitch")
    if wrap_pitch is not None and abs(wrap_pitch - pitch) > WRAP_TOLERANCE * pitch:
        reasons.append("wrap_pitch")
    return {
        "label": label,
        "phase": round(phase_px, 3),
        "joints_px": np.round(centers % width, 3).tolist(),
        "wrap_pitch_px": round(float(wrap_pitch), 3) if wrap_pitch is not None else None,
        "failures": reasons,
    }


def _course_edge_error(luma, boundaries, pitch_x, pitch_y, wrap_y):
    """Compare the same horizontal lip near the left and right boundaries."""
    reach = max(2, round(0.08 * pitch_x))
    probes = np.arange(-round(0.12 * pitch_y), round(0.12 * pitch_y) + 1)
    positions = boundaries.astype(int)[:, None] + probes
    positions = positions % luma.shape[0] if wrap_y else positions.clip(0, luma.shape[0] - 1)
    left = _signal(luma[:, :reach].mean(axis=1), "joints", pitch_y, wrap_y)[positions]
    right = _signal(luma[:, -reach:].mean(axis=1), "joints", pitch_y, wrap_y)[positions]
    offset = int(np.max(np.abs(probes[left.argmax(axis=1)] - probes[right.argmax(axis=1)])))
    weak = bool(np.any(left.max(axis=1) < 4) or np.any(right.max(axis=1) < 4))
    return offset, weak


def _audit_staggered(luma, spec, axis, report):
    height, width = luma.shape
    pitch_y, pitch_x = height / spec.rows, width / spec.columns
    failures = []
    if "y" in axis:
        y_metrics, _, _ = _global_axis(luma.T, "joints", spec.rows, spec.phase_y)
        boundaries = np.array(y_metrics["centers_px"])
        failures.extend(f"y.{failure}" for failure in y_metrics["failures"])
        if boundaries.size:
            first = np.argmin(np.abs(_distance(boundaries, spec.phase_y * pitch_y, height)))
            boundaries = np.roll(boundaries, -first)
        ends = np.roll(boundaries, -1)
        course_heights = (ends - boundaries) % height
        if spec.rows % 2:
            failures.append("y.wrap_order")
    else:
        # Locate visible courses inside the strip without linking its top and bottom.
        profile = _signal(luma.mean(axis=1), "joints", pitch_y, wrap=False)
        margin = max(1, round(0.15 * pitch_y))
        profile[:margin] = profile[-margin:] = 0
        boundaries = _centers(profile, max(4, 0.45 * np.percentile(profile, 98)), 2, 0.22 * pitch_y)
        boundaries = np.r_[0, boundaries]
        course_heights = np.diff(np.r_[boundaries, height])
        if boundaries.size != spec.rows:
            failures.append("y.visible_course_count")

    courses, offsets, wrap_offset, lip_error = [], [], None, None
    if boundaries.size == spec.rows and np.all(course_heights >= 12):
        courses = [
            _staggered_row(luma, start, length, spec, axis)
            for start, length in zip(boundaries, course_heights)
        ]
        for index, course in enumerate(courses, start=1):
            failures.extend(f"row_{index}.{reason}" for reason in course["failures"])
            if course["label"] != ("A" if index % 2 else "B"):
                failures.append(f"row_{index}.phase")
        lips = boundaries if "y" in axis else boundaries[1:]
        if "x" in axis and lips.size:
            lip_error, weak = _course_edge_error(luma, lips, pitch_x, pitch_y, "y" in axis)
            if weak or lip_error > max(2, TRACK_TOLERANCE * pitch_y):
                failures.append("x.course_edge_alignment")
        if all(course["phase"] is not None for course in courses):
            phases = np.array([course["phase"] for course in courses])
            offsets = np.abs(_distance(phases[1:], phases[:-1], pitch_x)).tolist()
            if any(abs(offset - pitch_x / 2) > 0.05 * pitch_x for offset in offsets):
                failures.append("half_offset")
            if "y" in axis:
                wrap_offset = float(abs(_distance(phases[0], phases[-1], pitch_x)))
                if courses[0]["label"] == courses[-1]["label"] and "y.wrap_order" not in failures:
                    failures.append("y.wrap_order")
                if abs(wrap_offset - pitch_x / 2) > 0.05 * pitch_x:
                    failures.append("y.wrap_half_offset")
    elif boundaries.size == spec.rows:
        failures.append("y.unmeasurable_course_height")

    return dict(
        report, verdict="FAIL" if failures else "PASS", failures=failures,
        detected_rows=int(boundaries.size), course_starts_y_px=boundaries.tolist(),
        course_intervals_px=course_heights.tolist(), courses=courses,
        adjacent_offsets_px=np.round(offsets, 3).tolist(),
        wrap_offset_px=round(wrap_offset, 3) if wrap_offset is not None else None,
        max_lip_offset_at_x_wrap_px=lip_error,
    )


def audit_grid(luma, spec, axis="xy"):
    """Measure spacing and continuity on the selected repeat axis or axes."""
    report = {
        "feature": spec.feature,
        "columns": spec.columns,
        "rows": spec.rows,
        "phase_x": spec.phase_x,
        "phase_y": spec.phase_y,
    }
    if min(luma.shape[1] / spec.columns, luma.shape[0] / spec.rows) < 12:
        return dict(report, verdict="FAIL", failures=["resolution_below_12_px_per_period"])
    if spec.feature == "staggered":
        return _audit_staggered(luma, spec, axis, report)
    x_metrics, x_centers, x_contrast = _global_axis(luma, spec.feature, spec.columns, spec.phase_x)
    y_metrics, y_centers, y_contrast = _global_axis(luma.T, spec.feature, spec.rows, spec.phase_y)
    axes = {}
    if "x" in axis:
        _track_axis(luma, spec.feature, x_metrics, x_centers, x_contrast, y_centers,
                    luma.shape[0] / spec.rows, wrap_tangent="y" in axis)
        axes["x"] = x_metrics
    if "y" in axis:
        _track_axis(luma.T, spec.feature, y_metrics, y_centers, y_contrast, x_centers,
                    luma.shape[1] / spec.columns, wrap_tangent="x" in axis)
        axes["y"] = y_metrics
    failures = [f"{axis}.{reason}" for axis, data in axes.items() for reason in data["failures"]]
    return dict(report, verdict="FAIL" if failures else "PASS", axes=axes, failures=failures)
