"""Fit a level perspective camera to measured horizontal landmarks, using NumPy."""
import argparse
import json
from math import atan, degrees, radians
from pathlib import Path
import numpy as np


def fit(data):
    w, h = map(int, data["size"])
    x, y, heading, hfov = map(float, data["start"])
    radius = float(data.get("radius_m", 30))
    if min(w, h, radius) <= 0 or not 2 <= hfov <= 145:
        raise ValueError("Check size, search radius and initial horizontal FOV (2..145 degrees).")
    rows = data["points"]
    if len(rows) < 5:
        raise ValueError("Use at least five distinct landmarks at multiple distances.")
    p = np.array([[r["x"], r["y"], r["u"]] for r in rows], dtype=float)
    if not np.isfinite(p).all() or (p[:, 2] < 0).any() or (p[:, 2] > w).any():
        raise ValueError("Expected finite metre coordinates and u in image pixels.")
    if len(np.unique(p[:, :2], axis=0)) < 5:
        raise ValueError("Duplicate horizontal landmarks.")
    def logf(deg):
        return np.log(w / (2*np.tan(radians(deg/2))))
    initial = np.array([x, y, radians(heading), logf(hfov)])
    low = np.array([x-radius, y-radius, initial[2]-np.pi/3, logf(145)])
    high = np.array([x+radius, y+radius, initial[2]+np.pi/3, logf(2)])
    def project(v):
        dx, dy = p[:, 0]-v[0], p[:, 1]-v[1]
        s, c = np.sin(v[2]), np.cos(v[2])
        depth = s*dx+c*dy
        if depth.min() <= 0.01:
            raise ValueError("Landmark behind camera. Check initial position and bearing.")
        return w/2 + np.exp(v[3])*(c*dx-s*dy)/depth - p[:, 2]
    v = initial.copy()
    residual = project(v)
    damping = 0.001
    for _ in range(100):
        jac = np.column_stack([(project(v+d)-residual)/d.sum()
                               for d in np.diag([1e-5, 1e-5, 1e-7, 1e-7])])
        scale = np.linalg.norm(jac, axis=0)
        if (scale < 1e-9).any() or np.linalg.matrix_rank(jac) < 4:
            raise ValueError("Degenerate geometry. Add separated foreground and background anchors.")
        a = jac/scale
        step = np.linalg.solve(a.T@a+damping*np.eye(4), a.T@residual)/scale
        nxt = np.clip(v-step, low, high)
        try:
            e = project(nxt)
        except ValueError:
            damping *= 10
            continue
        if e@e < residual@residual:
            v, residual = nxt, e
            damping = max(1e-9, damping*0.3)
            if np.linalg.norm(step) < 1e-8:
                break
        else:
            damping *= 10
            if damping > 1e10:
                break
    f = float(np.exp(v[3]))
    warnings = []
    if np.any(np.isclose(v, low) | np.isclose(v, high)):
        warnings.append("Fit hit a bound. Recheck the start and search area.")
    if np.linalg.cond(a) > 1000:
        warnings.append("Weak geometry. Check another view and try other starting positions.")
    if np.max(np.abs(residual))/w > .02:
        warnings.append("Large residual. Verify each landmark, crop, tilt and lens distortion.")
    report = dict(size=[w, h], xy_m=v[:2].tolist(), bearing_deg=degrees(v[2]) % 360,
                  horizontal_fov_deg=degrees(2*atan(w/(2*f))), lens_px=f,
                  sensor_fit="HORIZONTAL", sensor_width_mm=36, lens_mm=36*f/w,
                  rms_px=float(np.sqrt(np.mean(residual**2))),
                  error_px=[dict(label=r["label"], du=round(float(e), 2))
                            for r, e in zip(rows, residual)], warnings=warnings)
    if "horizon_v" in data:
        report["shift_y"] = (float(data["horizon_v"])-h/2)/w
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    print(json.dumps(fit(json.loads(args.input.read_text(encoding="utf-8-sig"))),
                     ensure_ascii=False, allow_nan=False, indent=2))
