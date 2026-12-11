#!/usr/bin/env python3
"""
ortho_tile_pipeline.py — One-Axis and Four-Way Tileable Texture Pipeline

Solves AI pseudo-seamless (伪四方) artifacts—edge discontinuities, 3x3 illumination
checkerboards, severed objects, and blurry cross-fade smears—via a dual-mode
toroidal pipeline:
  1. `prepare-cross`: Rolls the selected axes to expose seams. XY also detrends
     low-frequency lighting in YCbCr.
  2. `fuse-cross`: Anchors an AI-edited seam or cross, blends its bands and unrolls.
     XY also closes the short wrap segments on the outer edges of the cross.
  3. `heal-offline`: Corrects a single pair of edge bands or performs XY donor quilting.
  4. `audit`: Computes seam, lighting-drift, vignette, sharpness and optional
     grid geometry metrics, with proof sheets and a standalone HTML inspector.
"""

import argparse
import base64
import io
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

if __package__:
    from .grid_audit import GridSpec, audit_grid
else:
    from grid_audit import GridSpec, audit_grid


# ---------------------------------------------------------------------------
# Color space & image utilities
# ---------------------------------------------------------------------------

def load_rgb(path: Path, target_size: Optional[int] = None) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    if target_size is not None and (img.width != target_size or img.height != target_size):
        img = img.resize((target_size, target_size), Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.float32)


def load_working_rgb(path: Path, size: Optional[int], axis: str) -> np.ndarray:
    if axis == "xy":
        return load_rgb(path, target_size=size or 1024)
    with Image.open(path) as source:
        img = source.convert("RGB")
        if size is not None:
            scale = size / max(img.size)
            img = img.resize(tuple(max(2, round(edge * scale)) for edge in img.size), Image.Resampling.LANCZOS)
        return np.asarray(img, dtype=np.float32)


def save_rgb(rgb: np.ndarray, path: Path, quality: int = 95) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        img.save(path, format="JPEG", quality=quality, subsampling=0)
    else:
        img.save(path, format="PNG")


def rgb_to_ycbcr(rgb: np.ndarray) -> np.ndarray:
    r = rgb[:, :, 0]
    g = rgb[:, :, 1]
    b = rgb[:, :, 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b
    return np.stack([y, cb, cr], axis=-1).astype(np.float32)


def ycbcr_to_rgb(ycbcr: np.ndarray) -> np.ndarray:
    y = ycbcr[:, :, 0]
    cb = ycbcr[:, :, 1] - 128.0
    cr = ycbcr[:, :, 2] - 128.0
    r = y + 1.402 * cr
    g = y - 0.344136 * cb - 0.714136 * cr
    b = y + 1.772 * cb
    return np.clip(np.stack([r, g, b], axis=-1), 0.0, 255.0).astype(np.float32)


def perceptual_diff_sq(a_rgb: np.ndarray, b_rgb: np.ndarray) -> np.ndarray:
    """Weighted perceptual squared error in YCbCr space."""
    ya = rgb_to_ycbcr(a_rgb)
    yb = rgb_to_ycbcr(b_rgb)
    dy = ya[:, :, 0] - yb[:, :, 0]
    dcb = (ya[:, :, 1] - yb[:, :, 1]) * 0.75
    dcr = (ya[:, :, 2] - yb[:, :, 2]) * 0.75
    return dy * dy + dcb * dcb + dcr * dcr


# ---------------------------------------------------------------------------
# Low-order 2D polynomial illumination detrending (kills 3x3 checkerboards)
# ---------------------------------------------------------------------------

def detrend_lighting(
    rgb: np.ndarray,
    luma_strength: float = 0.90,
    chroma_strength: float = 0.65,
) -> np.ndarray:
    """Fits a smooth 2D quadratic surface on Y, Cb, Cr and subtracts zero-mean
    macro drift so directional lighting & vignettes vanish while local color
    clusters stay vibrant."""
    if luma_strength <= 0.0 and chroma_strength <= 0.0:
        return rgb.copy()

    h, w, _ = rgb.shape
    ycbcr = rgb_to_ycbcr(rgb)

    grid = 64
    small_pil = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize(
        (grid, grid), Image.Resampling.BILINEAR
    )
    small_ycbcr = rgb_to_ycbcr(np.asarray(small_pil, dtype=np.float32))

    us = np.linspace(-1.0, 1.0, grid, dtype=np.float64)
    vs = np.linspace(-1.0, 1.0, grid, dtype=np.float64)
    uu, vv = np.meshgrid(us, vs)
    u_flat = uu.ravel()
    v_flat = vv.ravel()
    A_fit = np.column_stack(
        [np.ones_like(u_flat), u_flat, v_flat, u_flat * u_flat, u_flat * v_flat, v_flat * v_flat]
    )

    uf = np.linspace(-1.0, 1.0, w, dtype=np.float32)
    vf = np.linspace(-1.0, 1.0, h, dtype=np.float32)
    uuf, vvf = np.meshgrid(uf, vf)

    out = ycbcr.copy()
    strengths = [luma_strength, chroma_strength, chroma_strength]
    for ch, strength in enumerate(strengths):
        if strength <= 0.0:
            continue
        target = small_ycbcr[:, :, ch].ravel().astype(np.float64)
        coeffs, _, _, _ = np.linalg.lstsq(A_fit, target, rcond=None)
        c0, c1, c2, c3, c4, c5 = [float(x) for x in coeffs]
        surf = c0 + c1 * uuf + c2 * vvf + c3 * (uuf * uuf) + c4 * (uuf * vvf) + c5 * (vvf * vvf)
        surf_zero = surf - float(np.mean(surf))
        out[:, :, ch] = out[:, :, ch] - surf_zero * strength

    out[:, :, 0] = np.clip(out[:, :, 0], 0.0, 255.0)
    out[:, :, 1] = np.clip(out[:, :, 1], 0.0, 255.0)
    out[:, :, 2] = np.clip(out[:, :, 2], 0.0, 255.0)
    return ycbcr_to_rgb(out)


# ---------------------------------------------------------------------------
# Vectorized Dynamic Programming Minimum-Error Boundary Cuts
# ---------------------------------------------------------------------------

def dp_vertical_cut(
    err_strip: np.ndarray,
    start_x: Optional[int] = None,
    end_x: Optional[int] = None,
) -> np.ndarray:
    """Computes minimum-cost vertical seam x(y) across err_strip of shape (H, W_s)."""
    h, w = err_strip.shape
    if w <= 1:
        return np.zeros(h, dtype=np.int32)

    cost = np.empty((h, w), dtype=np.float64)
    back = np.empty((h, w), dtype=np.int32)
    if start_x is not None:
        cost[0, :] = 1e15
        sx = int(np.clip(start_x, 0, w - 1))
        cost[0, sx] = float(err_strip[0, sx])
    else:
        cost[0, :] = err_strip[0, :].astype(np.float64)

    inf = 1e18
    for y in range(1, h):
        prev = cost[y - 1]
        left = np.empty(w, dtype=np.float64)
        left[0] = inf
        left[1:] = prev[:-1]

        right = np.empty(w, dtype=np.float64)
        right[-1] = inf
        right[:-1] = prev[1:]

        stacked = np.stack([left, prev, right], axis=0)
        choice = np.argmin(stacked, axis=0)  # 0->-1, 1->0, 2->+1
        min_prev = stacked[choice, np.arange(w)]
        cost[y] = err_strip[y].astype(np.float64) + min_prev
        back[y] = np.arange(w, dtype=np.int32) + (choice - 1)

    path = np.empty(h, dtype=np.int32)
    if end_x is not None:
        ex = int(np.clip(end_x, 0, w - 1))
        lo = max(0, ex - 1)
        hi = min(w, ex + 2)
        path[h - 1] = lo + int(np.argmin(cost[h - 1, lo:hi]))
    else:
        path[h - 1] = int(np.argmin(cost[h - 1]))

    for y in range(h - 1, 0, -1):
        path[y - 1] = int(np.clip(back[y, path[y]], 0, w - 1))
    return path


def dp_vertical_cut_circular(err_strip: np.ndarray) -> np.ndarray:
    """Computes a vertically wrap-consistent min-error cut (|path[-1]-path[0]| <= 1)."""
    h, w = err_strip.shape
    if w <= 1 or h < 4:
        return dp_vertical_cut(err_strip)
    # Pass 1 finds an optimal interior anchor point at row h // 2
    p1 = dp_vertical_cut(err_strip)
    mid = h // 2
    anchor_x = int(p1[mid])
    # Roll so anchor sits at row 0 and end sits adjacent to anchor_x
    rolled = np.roll(err_strip, -mid, axis=0)
    p2 = dp_vertical_cut(rolled, start_x=anchor_x, end_x=anchor_x)
    return np.roll(p2, mid)


def dp_horizontal_cut(
    err_strip: np.ndarray,
    start_y: Optional[int] = None,
    end_y: Optional[int] = None,
) -> np.ndarray:
    return dp_vertical_cut(err_strip.T, start_x=start_y, end_x=end_y)


def dp_horizontal_cut_circular(err_strip: np.ndarray) -> np.ndarray:
    return dp_vertical_cut_circular(err_strip.T)


# ---------------------------------------------------------------------------
# Multi-Band Laplacian Pyramid Blending
# ---------------------------------------------------------------------------

def _pyr_down(arr: np.ndarray) -> np.ndarray:
    h, w = arr.shape[:2]
    nh, nw = max(1, h // 2), max(1, w // 2)
    if arr.ndim == 2:
        pil = Image.fromarray(arr.astype(np.float32), mode="F").resize(
            (nw, nh), Image.Resampling.BILINEAR
        )
        return np.asarray(pil, dtype=np.float32)
    chans = [
        np.asarray(
            Image.fromarray(arr[:, :, c].astype(np.float32), mode="F").resize(
                (nw, nh), Image.Resampling.BILINEAR
            ),
            dtype=np.float32,
        )
        for c in range(arr.shape[2])
    ]
    return np.stack(chans, axis=-1)


def _pyr_up(arr: np.ndarray, target_hw: Tuple[int, int]) -> np.ndarray:
    th, tw = target_hw
    if arr.ndim == 2:
        pil = Image.fromarray(arr.astype(np.float32), mode="F").resize(
            (tw, th), Image.Resampling.BILINEAR
        )
        return np.asarray(pil, dtype=np.float32)
    chans = [
        np.asarray(
            Image.fromarray(arr[:, :, c].astype(np.float32), mode="F").resize(
                (tw, th), Image.Resampling.BILINEAR
            ),
            dtype=np.float32,
        )
        for c in range(arr.shape[2])
    ]
    return np.stack(chans, axis=-1)


def laplacian_blend(
    img_a: np.ndarray,
    img_b: np.ndarray,
    mask_01: np.ndarray,
    levels: int = 4,
) -> np.ndarray:
    """Blends img_a (where mask==1) and img_b (where mask==0) via multi-band
    Laplacian pyramid reconstruction without blurry feather cross-fades."""
    h, w = img_a.shape[:2]
    max_levels = max(1, min(levels, int(np.floor(np.log2(max(2, min(h, w))))) - 1))

    ga = [img_a.astype(np.float32)]
    gb = [img_b.astype(np.float32)]
    gm = [np.clip(mask_01.astype(np.float32), 0.0, 1.0)]

    for _ in range(max_levels):
        ga.append(_pyr_down(ga[-1]))
        gb.append(_pyr_down(gb[-1]))
        gm.append(_pyr_down(gm[-1]))

    la = []
    lb = []
    for i in range(max_levels):
        th, tw = ga[i].shape[:2]
        la.append(ga[i] - _pyr_up(ga[i + 1], (th, tw)))
        lb.append(gb[i] - _pyr_up(gb[i + 1], (th, tw)))
    la.append(ga[-1])
    lb.append(gb[-1])

    ls = []
    for i in range(max_levels + 1):
        m = gm[i][:, :, None]
        ls.append(la[i] * m + lb[i] * (1.0 - m))

    cur = ls[-1]
    for i in range(max_levels - 1, -1, -1):
        th, tw = ls[i].shape[:2]
        cur = _pyr_up(cur, (th, tw)) + ls[i]

    return np.clip(cur, 0.0, 255.0).astype(np.float32)


# ---------------------------------------------------------------------------
# Toroidal Strip & Localized Patch Quilters
# ---------------------------------------------------------------------------

def quilt_horizontal_seam(
    rolled_rgb: np.ndarray,
    band_half: int,
    core_half: int,
) -> np.ndarray:
    """Heals the horizontal seam at y = H//2 across all x (circularly) by
    splicing the best-matching clean interior donor strip via circular DP
    min-error cuts and Laplacian blending."""
    h, w, _ = rolled_rgb.shape
    cy = h // 2
    band_h = 2 * band_half
    margin = band_half - core_half
    if margin < 8:
        margin = max(8, band_half // 2)

    y0 = cy - band_half
    y1 = cy + band_half
    target = rolled_rgb[y0:y1, :, :]
    target_ycbcr = rgb_to_ycbcr(target)

    # Transition mask rows (exclude the broken seam core)
    top_slice = slice(0, margin)
    bot_slice = slice(band_h - margin, band_h)

    y_candidates = []
    top_limit = y0 - 12 - band_h
    if top_limit > int(0.08 * h):
        y_candidates.extend(range(int(0.08 * h), top_limit, 10))
    bot_start = y1 + 12
    bot_limit = int(0.92 * h) - band_h
    if bot_limit > bot_start:
        y_candidates.extend(range(bot_start, bot_limit, 10))
    if not y_candidates:
        y_candidates = [max(0, y0 - band_h - 4)]

    dx_shifts = [int(round(w * r)) for r in (0.24, 0.37, 0.50, 0.63, 0.76)]
    full_ycbcr = rgb_to_ycbcr(rolled_rgb)

    best_score = float("inf")
    best_yc = y_candidates[0]
    best_dx = dx_shifts[0]

    t_top = target_ycbcr[top_slice, ::4, :]
    t_bot = target_ycbcr[bot_slice, ::4, :]

    for yc in y_candidates:
        cand_y = full_ycbcr[yc : yc + band_h, :, :]
        for dx in dx_shifts:
            cand_s = np.roll(cand_y, dx, axis=1)
            d_top = cand_s[top_slice, ::4, :] - t_top
            d_bot = cand_s[bot_slice, ::4, :] - t_bot
            score = float(np.mean(d_top * d_top) + np.mean(d_bot * d_bot))
            if score < best_score:
                best_score = score
                best_yc = yc
                best_dx = dx

    donor = np.roll(rolled_rgb[best_yc : best_yc + band_h, :, :], best_dx, axis=1)
    err = perceptual_diff_sq(target, donor)

    cut_top = dp_horizontal_cut_circular(err[top_slice, :])  # shape (W,) in [0, margin)
    cut_bot = (band_h - margin) + dp_horizontal_cut_circular(err[bot_slice, :])

    ys = np.arange(band_h, dtype=np.int32)[:, None]
    mask_band = ((ys >= cut_top[None, :]) & (ys <= cut_bot[None, :])).astype(np.float32)

    # Pad vertically with target/rolled context and circularly along X so wrap is seamless
    pad_y = 24
    pad_x = 32
    win_y0 = y0 - pad_y
    win_y1 = y1 + pad_y
    if win_y0 >= 0 and win_y1 <= h:
        base_win = rolled_rgb[win_y0:win_y1, :, :]
        donor_win = base_win.copy()
        donor_win[pad_y : pad_y + band_h, :, :] = donor
        mask_win = np.zeros((band_h + 2 * pad_y, w), dtype=np.float32)
        mask_win[pad_y : pad_y + band_h, :] = mask_band

        base_p = np.pad(base_win, ((0, 0), (pad_x, pad_x), (0, 0)), mode="wrap")
        donor_p = np.pad(donor_win, ((0, 0), (pad_x, pad_x), (0, 0)), mode="wrap")
        mask_p = np.pad(mask_win, ((0, 0), (pad_x, pad_x)), mode="wrap")

        blended_p = laplacian_blend(donor_p, base_p, mask_p, levels=3)
        out = rolled_rgb.copy()
        out[win_y0:win_y1, :, :] = blended_p[:, pad_x : pad_x + w, :]
        return out

    blended = laplacian_blend(
        np.pad(donor, ((0, 0), (pad_x, pad_x), (0, 0)), mode="wrap"),
        np.pad(target, ((0, 0), (pad_x, pad_x), (0, 0)), mode="wrap"),
        np.pad(mask_band, ((0, 0), (pad_x, pad_x)), mode="wrap"),
        levels=3,
    )
    out = rolled_rgb.copy()
    out[y0:y1, :, :] = blended[:, pad_x : pad_x + w, :]
    return out


def quilt_vertical_seam(
    rolled_rgb: np.ndarray,
    band_half: int,
    core_half: int,
) -> np.ndarray:
    t_in = np.transpose(rolled_rgb, (1, 0, 2))
    t_out = quilt_horizontal_seam(t_in, band_half=band_half, core_half=core_half)
    return np.transpose(t_out, (1, 0, 2))


def quilt_center_patch(
    img: np.ndarray,
    patch_h: int,
    patch_w: int,
    margin: int = 20,
) -> np.ndarray:
    """Heals a small localized discontinuity centered at (H//2, W//2) by finding
    the best matching interior donor patch and blending along a 4-sided DP
    min-error closed boundary inside the outer margin ring."""
    h, w, _ = img.shape
    patch_h = min(patch_h, h - 16)
    patch_w = min(patch_w, w - 16)
    cy, cx = h // 2, w // 2
    y0 = cy - patch_h // 2
    x0 = cx - patch_w // 2
    y1 = y0 + patch_h
    x1 = x0 + patch_w

    target = img[y0:y1, x0:x1, :]
    t_ycbcr = rgb_to_ycbcr(target)
    full_ycbcr = rgb_to_ycbcr(img)

    # Ring mask for candidate search
    ring = np.zeros((patch_h, patch_w), dtype=bool)
    ring[:margin, :] = True
    ring[-margin:, :] = True
    ring[:, :margin] = True
    ring[:, -margin:] = True
    t_ring = t_ycbcr[ring]

    step_y = max(12, h // 36)
    step_x = max(12, w // 36)
    best_score = float("inf")
    best_yx = (int(0.12 * h), int(0.12 * w))

    for yc in range(int(0.06 * h), h - patch_h - int(0.06 * h), step_y):
        for xc in range(int(0.06 * w), w - patch_w - int(0.06 * w), step_x):
            # Exclude overlapping the broken patch itself
            if abs((yc + patch_h // 2) - cy) < patch_h * 0.75 and abs((xc + patch_w // 2) - cx) < patch_w * 0.75:
                continue
            cand = full_ycbcr[yc : yc + patch_h, xc : xc + patch_w, :]
            diff = cand[ring] - t_ring
            score = float(np.mean(diff * diff))
            if score < best_score:
                best_score = score
                best_yx = (yc, xc)

    donor = img[best_yx[0] : best_yx[0] + patch_h, best_yx[1] : best_yx[1] + patch_w, :]
    err = perceptual_diff_sq(target, donor)

    cut_top = dp_horizontal_cut(err[:margin, :])
    cut_bot = (patch_h - margin) + dp_horizontal_cut(err[patch_h - margin :, :])
    cut_left = dp_vertical_cut(err[:, :margin])
    cut_right = (patch_w - margin) + dp_vertical_cut(err[:, patch_w - margin :])

    ys = np.arange(patch_h, dtype=np.int32)[:, None]
    xs = np.arange(patch_w, dtype=np.int32)[None, :]
    mask_patch = (
        (ys >= cut_top[None, :])
        & (ys <= cut_bot[None, :])
        & (xs >= cut_left[:, None])
        & (xs <= cut_right[:, None])
    ).astype(np.float32)

    pad = 24
    wy0 = max(0, y0 - pad)
    wy1 = min(h, y1 + pad)
    wx0 = max(0, x0 - pad)
    wx1 = min(w, x1 + pad)

    base_win = img[wy0:wy1, wx0:wx1, :]
    donor_win = base_win.copy()
    py0, px0 = y0 - wy0, x0 - wx0
    donor_win[py0 : py0 + patch_h, px0 : px0 + patch_w, :] = donor
    mask_win = np.zeros(base_win.shape[:2], dtype=np.float32)
    mask_win[py0 : py0 + patch_h, px0 : px0 + patch_w] = mask_patch

    blended_win = laplacian_blend(donor_win, base_win, mask_win, levels=3)
    out = img.copy()
    out[wy0:wy1, wx0:wx1, :] = blended_win
    return out


# ---------------------------------------------------------------------------
# Mode A: Perimeter-Locked Cross Calibration & DP Min-Cut Fusion
# ---------------------------------------------------------------------------

def calibrate_to_anchor(
    healed: np.ndarray,
    rolled: np.ndarray,
    anchor_mask: np.ndarray,
) -> Tuple[np.ndarray, float]:
    """Aligns healed_cross color/exposure and gentle linear drift onto rolled_cross
    strictly using the untouched outer 4 quadrants (`anchor_mask`)."""
    h, w, _ = rolled.shape
    r_y = rgb_to_ycbcr(rolled)[:, :, 0][anchor_mask]
    e_y = rgb_to_ycbcr(healed)[:, :, 0][anchor_mask]

    r_std = float(np.std(r_y))
    e_std = float(np.std(e_y))
    if r_std < 1e-5 or e_std < 1e-5:
        corr = 0.0
    else:
        corr = float(np.corrcoef(r_y, e_y)[0, 1])

    # Step 1: Per-channel mean/std matching on anchor_mask
    e_cal = healed.astype(np.float32).copy()
    for ch in range(3):
        rv = rolled[:, :, ch][anchor_mask]
        ev = healed[:, :, ch][anchor_mask]
        mu_r, sd_r = float(np.mean(rv)), float(np.std(rv))
        mu_e, sd_e = float(np.mean(ev)), float(np.std(ev))
        scale = sd_r / max(sd_e, 1e-4)
        scale = float(np.clip(scale, 0.75, 1.35))
        e_cal[:, :, ch] = (e_cal[:, :, ch] - mu_e) * scale + mu_r

    # Step 2: Fit linear plane [1, u, v] on residual over subsampled anchor pixels
    uf = np.linspace(-1.0, 1.0, w, dtype=np.float32)
    vf = np.linspace(-1.0, 1.0, h, dtype=np.float32)
    uuf, vvf = np.meshgrid(uf, vf)
    mask_sub = anchor_mask[::4, ::4]
    u_s = uuf[::4, ::4][mask_sub].astype(np.float64)
    v_s = vvf[::4, ::4][mask_sub].astype(np.float64)
    A = np.column_stack([np.ones_like(u_s), u_s, v_s])

    for ch in range(3):
        res_s = (rolled[::4, ::4, ch][mask_sub] - e_cal[::4, ::4, ch][mask_sub]).astype(np.float64)
        coeffs, _, _, _ = np.linalg.lstsq(A, res_s, rcond=None)
        c0, c1, c2 = [float(x) for x in coeffs]
        plane = c0 + c1 * uuf + c2 * vvf
        e_cal[:, :, ch] = e_cal[:, :, ch] + np.clip(plane, -18.0, 18.0)

    return np.clip(e_cal, 0.0, 255.0).astype(np.float32), corr


def fuse_cross_edit(
    rolled_rgb: np.ndarray,
    healed_rgb: np.ndarray,
    band_ratio: float = 0.24,
    core_ratio: float = 0.11,
) -> Tuple[np.ndarray, float]:
    """Fuses AI-healed central '+' cross onto perimeter-locked rolled_rgb via
    DP min-error boundary cuts + Laplacian blend, then closes wrap Segments A & B
    and unrolls (-W/2, -H/2)."""
    h, w, _ = rolled_rgb.shape
    cy, cx = h // 2, w // 2
    band_half = max(32, int(round(min(h, w) * band_ratio)))
    core_half = max(16, min(band_half - 12, int(round(min(h, w) * core_ratio))))

    ys = np.arange(h, dtype=np.int32)[:, None]
    xs = np.arange(w, dtype=np.int32)[None, :]
    anchor_mask = (np.abs(xs - cx) > band_half) & (np.abs(ys - cy) > band_half)

    e_cal, anchor_corr = calibrate_to_anchor(healed_rgb, rolled_rgb, anchor_mask)
    err = perceptual_diff_sq(e_cal, rolled_rgb)

    # Horizontal arm cuts (inside y transitions above/below center)
    hy0 = cy - band_half
    hy1 = cy + band_half
    h_margin = band_half - core_half
    cut_top = hy0 + dp_horizontal_cut(err[hy0 : hy0 + h_margin, :])
    cut_bot = (hy1 - h_margin) + dp_horizontal_cut(err[hy1 - h_margin : hy1, :])
    mask_h = ((ys >= cut_top[None, :]) & (ys <= cut_bot[None, :])).astype(np.float32)

    # Vertical arm cuts (inside x transitions left/right of center)
    vx0 = cx - band_half
    vx1 = cx + band_half
    v_margin = band_half - core_half
    cut_left = vx0 + dp_vertical_cut(err[:, vx0 : vx0 + v_margin])
    cut_right = (vx1 - v_margin) + dp_vertical_cut(err[:, vx1 - v_margin : vx1])
    mask_v = ((xs >= cut_left[:, None]) & (xs <= cut_right[:, None])).astype(np.float32)

    mask_cross = np.maximum(mask_h, mask_v)
    r1 = laplacian_blend(e_cal, rolled_rgb, mask_cross, levels=3)

    # Close Segment A (top/bottom wrap of vertical cross arm): roll Y by H/2
    r1_ry = np.roll(r1, cy, axis=0)
    seg_a_h = max(96, int(round(0.14 * h)))
    seg_a_w = min(w - 24, 2 * band_half + 48)
    r1_ry = quilt_center_patch(r1_ry, patch_h=seg_a_h, patch_w=seg_a_w, margin=20)
    r2 = np.roll(r1_ry, -cy, axis=0)

    # Close Segment B (left/right wrap of horizontal cross arm): roll X by W/2
    r2_rx = np.roll(r2, cx, axis=1)
    seg_b_h = min(h - 24, 2 * band_half + 48)
    seg_b_w = max(96, int(round(0.14 * w)))
    r2_rx = quilt_center_patch(r2_rx, patch_h=seg_b_h, patch_w=seg_b_w, margin=20)
    r3 = np.roll(r2_rx, -cx, axis=1)

    # Unroll (-H/2, -W/2) back to true tile coordinates
    final = np.roll(np.roll(r3, -cy, axis=0), -cx, axis=1)

    # Gentle safety detrend if needed
    m = audit_tile(final)
    if m["max_edge_luma_drift"] > 4.0 or m["vignette_delta"] > 5.0:
        final = detrend_lighting(final, luma_strength=0.45, chroma_strength=0.25)

    return final, anchor_corr


def single_band(length: int, ratio: float) -> int:
    return min(max(2, round(length * ratio)), (length - 1) // 2)


def fuse_single_edit(rolled_rgb, healed_rgb, axis, band_ratio, core_ratio):
    """Fuse an edited center strip, locking pixels outside the selected band."""
    dim = 1 if axis == "x" else 0
    base = np.moveaxis(rolled_rgb, dim, 0)
    edit = np.moveaxis(healed_rgb, dim, 0)
    length, width, _ = base.shape
    center = length // 2
    band = single_band(length, band_ratio)
    if band < 2:
        raise ValueError("Single-axis fusion needs at least five pixels on the repeat axis")
    core = min(max(1, round(length * core_ratio)), band - 1)
    positions = np.arange(length)[:, None]
    anchor = np.broadcast_to((positions < center - band) | (positions >= center + band), (length, width))
    calibrated, corr = calibrate_to_anchor(edit, base, anchor)
    error = perceptual_diff_sq(calibrated, base)
    top = center - band + dp_horizontal_cut(error[center - band : center - core])
    bottom = center + core + dp_horizontal_cut(error[center + core : center + band])
    mask = ((positions >= top[None, :]) & (positions <= bottom[None, :])).astype(np.float32)
    fused = laplacian_blend(calibrated, base, mask, levels=3)
    fused[anchor] = base[anchor]
    return np.moveaxis(np.roll(fused, -center, axis=0), 0, dim), corr


def heal_single_wrap(rgb: np.ndarray, axis: str, band_px: int = 8) -> np.ndarray:
    """Close one wrap with a tapered additive endpoint correction."""
    dim = 1 if axis == "x" else 0
    image = np.moveaxis(rgb.copy(), dim, 0)
    band = min(band_px, image.shape[0] // 2)
    difference = image[-1] - image[0]
    padded = np.pad(difference, ((2, 2), (0, 0)), mode="edge")
    samples = [padded[offset : offset + difference.shape[0]] for offset in range(5)]
    correction = np.average(samples, axis=0, weights=[1, 2, 3, 2, 1]).astype(np.float32) / 2
    t = np.linspace(1, 0, band, dtype=np.float32)
    taper = (t * t * (3 - 2 * t))[:, None, None]
    image[:band] += taper * correction
    image[-band:] -= taper[::-1] * correction
    return np.clip(np.moveaxis(image, 0, dim), 0, 255)


# ---------------------------------------------------------------------------
# Objective Mathematical Seam & Lighting Auditor
# ---------------------------------------------------------------------------

def audit_tile(rgb: np.ndarray, grid: Optional[GridSpec] = None, axis: str = "xy") -> Dict[str, Any]:
    h, w, _ = rgb.shape
    ycbcr = rgb_to_ycbcr(rgb)
    # Weight Y=1.0, Cb/Cr=0.7 for boundary jump evaluation
    scaled = ycbcr.copy()
    scaled[:, :, 1] *= 0.7
    scaled[:, :, 2] *= 0.7

    dx = np.linalg.norm(scaled[:, 1:, :] - scaled[:, :-1, :], axis=-1)
    dy = np.linalg.norm(scaled[1:, :, :] - scaled[:-1, :, :], axis=-1)
    seam_x_jump = float(np.mean(np.linalg.norm(scaled[:, -1, :] - scaled[:, 0, :], axis=-1)))
    seam_y_jump = float(np.mean(np.linalg.norm(scaled[-1, :, :] - scaled[0, :, :], axis=-1)))

    mean_dx = float(np.mean(dx))
    mean_dy = float(np.mean(dy))
    seam_ratio_x = seam_x_jump / max(mean_dx, 1e-5)
    seam_ratio_y = seam_y_jump / max(mean_dy, 1e-5)

    # Macro directional luma drift (12% outer strips)
    strip_w = max(4, int(round(0.12 * w)))
    strip_h = max(4, int(round(0.12 * h)))
    y_ch = ycbcr[:, :, 0]
    drift_x = abs(float(np.mean(y_ch[:, :strip_w])) - float(np.mean(y_ch[:, -strip_w:])))
    drift_y = abs(float(np.mean(y_ch[:strip_h, :])) - float(np.mean(y_ch[-strip_h:, :])))
    max_drift = max(drift_x, drift_y) if axis == "xy" else (drift_x if axis == "x" else drift_y)

    # Radial vignette delta (center 50% vs outer 20% ring)
    cy0, cy1 = int(round(0.25 * h)), int(round(0.75 * h))
    cx0, cx1 = int(round(0.25 * w)), int(round(0.75 * w))
    center_mean = float(np.mean(y_ch[cy0:cy1, cx0:cx1]))
    ry0, ry1 = int(round(0.20 * h)), int(round(0.80 * h))
    rx0, rx1 = int(round(0.20 * w)), int(round(0.80 * w))
    outer_mask = np.ones((h, w), dtype=bool)
    outer_mask[ry0:ry1, rx0:rx1] = False
    outer_mean = float(np.mean(y_ch[outer_mask]))
    vignette_delta = abs(center_mean - outer_mean)

    # Seam sharpness ratio (detects blurry cross smears)
    gy, gx = np.gradient(y_ch)
    grad_mag = np.hypot(gx, gy)
    band_px = max(4, int(round(0.04 * min(h, w))))
    seam_band = np.zeros((h, w), dtype=bool)
    if "x" in axis:
        x_band = min(band_px if axis == "xy" else max(1, round(0.04 * w)), max(1, (w - 1) // 2))
        seam_band[:, :x_band] = seam_band[:, -x_band:] = True
    if "y" in axis:
        y_band = min(band_px if axis == "xy" else max(1, round(0.04 * h)), max(1, (h - 1) // 2))
        seam_band[:y_band, :] = seam_band[-y_band:, :] = True
    seam_grad = float(np.mean(grad_mag[seam_band]))
    int_grad = float(np.mean(grad_mag[~seam_band])) if (~seam_band).any() else seam_grad
    sharpness_ratio = seam_grad / max(int_grad, 1e-5)

    # Verdict
    active_ratio = max(seam_ratio_x, seam_ratio_y) if axis == "xy" else (seam_ratio_x if axis == "x" else seam_ratio_y)
    active_vignette = vignette_delta if axis == "xy" else 0.0
    if (
        active_ratio <= 1.25
        and max_drift <= 8.0
        and active_vignette <= 10.0
        and sharpness_ratio >= 0.75
    ):
        verdict = "PASS"
    elif (
        active_ratio <= 1.40
        and max_drift <= 12.0
        and active_vignette <= 14.0
        and sharpness_ratio >= 0.65
    ):
        verdict = "WARN"
    else:
        verdict = "FAIL"

    metrics = {
        "verdict": verdict,
        "width": int(w),
        "height": int(h),
        "seam_ratio_x": round(seam_ratio_x, 4),
        "seam_ratio_y": round(seam_ratio_y, 4),
        "edge_luma_drift_x": round(drift_x, 3),
        "edge_luma_drift_y": round(drift_y, 3),
        "max_edge_luma_drift": round(max_drift, 3),
        "vignette_delta": round(vignette_delta, 3),
        "seam_sharpness_ratio": round(sharpness_ratio, 4),
    }
    if axis != "xy":
        metrics["axis"] = axis
    if grid is not None:
        geometry = audit_grid(y_ch, grid, axis)
        metrics["photometric_verdict"] = verdict
        metrics["geometry"] = geometry
        if geometry["verdict"] != "PASS":
            metrics["verdict"] = "FAIL"
    return metrics


# ---------------------------------------------------------------------------
# Visual Proof Sheet & Standalone HTML Inspector Export
# ---------------------------------------------------------------------------

def _load_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for fp in candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _fit_proof_card(img: Image.Image, size: int) -> Image.Image:
    img.thumbnail((size, size), Image.Resampling.LANCZOS)
    card = Image.new("RGB", (size, size), (17, 22, 28))
    card.paste(img, ((size - img.width) // 2, (size - img.height) // 2))
    return card


def _make_t_junction_crop(rgb: np.ndarray, out_size: int, axis: str = "xy") -> Image.Image:
    """Tiles 2x2 and extracts the exact center 50% crop (zoomed 2x to out_size)
    with small outer tick marks pointing to the seam axes."""
    arr = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    tile = Image.fromarray(arr, mode="RGB")
    w, h = tile.size
    nx, ny = 1 + int("x" in axis), 1 + int("y" in axis)
    two = Image.new("RGB", (w * nx, h * ny))
    for y in range(ny):
        for x in range(nx):
            two.paste(tile, (x * w, y * h))
    left, top = (nx - 1) * (w // 2), (ny - 1) * (h // 2)
    crop = two.crop((left, top, left + w, top + h))
    if axis == "xy":
        crop = crop.resize((out_size, out_size), Image.Resampling.BICUBIC)
    else:
        crop = _fit_proof_card(crop, out_size)
    draw = ImageDraw.Draw(crop)
    tick = 14
    mid = out_size // 2
    col = (255, 196, 64)
    # Subtle outer tick indicators only (never draw lines over the seam itself)
    if "x" in axis:
        draw.line([(mid, 0), (mid, tick)], fill=col, width=3)
        draw.line([(mid, out_size - tick), (mid, out_size)], fill=col, width=3)
    if "y" in axis:
        draw.line([(0, mid), (tick, mid)], fill=col, width=3)
        draw.line([(out_size - tick, mid), (out_size, mid)], fill=col, width=3)
    return crop


def render_proof_sheet(
    final_rgb: np.ndarray,
    final_metrics: Dict[str, Any],
    out_path: Path,
    raw_rgb: Optional[np.ndarray] = None,
    raw_metrics: Optional[Dict[str, Any]] = None,
) -> None:
    pad = 28
    card_sz = 360
    wall_sz = 1120 if raw_rgb is not None else 748
    n_top = 3 if raw_rgb is not None else 2
    top_w = n_top * card_sz + (n_top - 1) * pad
    canvas_w = max(top_w, wall_sz) + 2 * pad
    axis = final_metrics.get("axis", "xy")
    geometry = final_metrics.get("geometry")
    header_h = 108 if geometry else 84
    label_h = 34
    nx, ny = (3 if "x" in axis else 1), (3 if "y" in axis else 1)
    h, w = final_rgb.shape[:2]
    if axis == "xy":
        tile_w = tile_h = wall_sz // 3
    else:
        scale = min(wall_sz / (nx * w), wall_sz / (ny * h))
        tile_w, tile_h = max(1, round(w * scale)), max(1, round(h * scale))
    canvas_h = header_h + label_h + card_sz + pad + label_h + tile_h * ny + pad

    canvas = Image.new("RGB", (canvas_w, canvas_h), (17, 22, 28))
    draw = ImageDraw.Draw(canvas)
    f_title = _load_font(26)
    f_sub = _load_font(16)
    f_lbl = _load_font(15)

    verdict = final_metrics["verdict"]
    v_col = (72, 214, 132) if verdict == "PASS" else ((246, 189, 65) if verdict == "WARN" else (240, 88, 88))
    scope = "" if axis == "xy" else f"  {axis.upper()}-ONLY"
    draw.text((pad, 16), f"ORTHO-TILE PROOF SHEET{scope}  [{verdict}]", fill=v_col, font=f_title)
    seam_fields = "  ".join(f"seam_{a}={final_metrics[f'seam_ratio_{a}']}" for a in axis)
    summary = (
        f"{seam_fields}  drift={final_metrics['max_edge_luma_drift']}  "
        f"sharpness={final_metrics['seam_sharpness_ratio']}"
    )
    if axis == "xy":
        summary += f"  vignette={final_metrics['vignette_delta']}"
    draw.text((pad, 50), summary, fill=(186, 198, 212), font=f_sub)
    if geometry:
        counts = "  ".join(
            f"{axis.upper()}: {data['detected_count']}/{data['expected_count']}"
            for axis, data in geometry.get("axes", {}).items()
        )
        if geometry.get("courses"):
            labels = "".join(course["label"] or "?" for course in geometry["courses"][:20])
            counts = f"Courses {labels}"
            if geometry["wrap_offset_px"] is not None:
                counts += f"  wrap shift {geometry['wrap_offset_px']} px"
        failures = ", ".join(geometry["failures"][:3])
        if len(geometry["failures"]) > 3:
            failures += " (see report)"
        draw.text((pad, 76), f"Grid {geometry['verdict']}  {counts}  {failures}", fill=(186, 198, 212), font=f_sub)

    y_top = header_h
    tile = Image.fromarray(np.clip(np.rint(final_rgb), 0, 255).astype(np.uint8))
    pair_label = "2x2 T-Junction" if axis == "xy" else f"{axis.upper()} Seam"
    cards = [
        (
            "1. Final 1x1 Tile",
            tile.resize((card_sz, card_sz), Image.Resampling.LANCZOS) if axis == "xy" else _fit_proof_card(tile.copy(), card_sz),
        ),
        (
            f"2. Final {pair_label}",
            _make_t_junction_crop(final_rgb, card_sz, axis),
        ),
    ]
    if raw_rgb is not None:
        raw_lbl = f"3. Raw Before {pair_label}"
        if raw_metrics is not None:
            ratios = ", ".join(f"s{a}={raw_metrics[f'seam_ratio_{a}']}" for a in axis)
            raw_lbl += f" ({ratios})"
        cards.append((raw_lbl, _make_t_junction_crop(raw_rgb, card_sz, axis)))

    x_start = (canvas_w - (len(cards) * card_sz + (len(cards) - 1) * pad)) // 2
    for idx, (lbl, img) in enumerate(cards):
        cx = x_start + idx * (card_sz + pad)
        draw.text((cx, y_top), lbl, fill=(224, 232, 240), font=f_lbl)
        canvas.paste(img, (cx, y_top + label_h))

    y_wall_lbl = y_top + label_h + card_sz + pad
    wx_start = (canvas_w - tile_w * nx) // 2
    draw.text(
        (wx_start, y_wall_lbl),
        f"{ny}x{nx} Tiling Preview",
        fill=(224, 232, 240),
        font=f_lbl,
    )
    tile_s = tile.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
    wy = y_wall_lbl + label_h
    for gy in range(ny):
        for gx in range(nx):
            canvas.paste(tile_s, (wx_start + gx * tile_w, wy + gy * tile_h))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="JPEG", quality=93, subsampling=0)


def _rgb_to_data_uri(rgb: np.ndarray, max_dim: int = 1024) -> str:
    arr = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    if img.width > max_dim or img.height > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def export_html_inspector(
    html_out: Path,
    final_rgb: np.ndarray,
    final_metrics: Dict[str, Any],
    raw_rgb: Optional[np.ndarray] = None,
    raw_metrics: Optional[Dict[str, Any]] = None,
    title: str = "Ortho-Tile Seamless Inspector",
) -> None:
    template_path = Path(__file__).resolve().parent / "tile_inspector.html"
    if not template_path.exists():
        print(f"[warn] HTML inspector template missing at {template_path}", file=sys.stderr)
        return
    html_text = template_path.read_text(encoding="utf-8")
    payload = {
        "title": title,
        "finalSrc": _rgb_to_data_uri(final_rgb),
        "finalMetrics": final_metrics,
        "rawSrc": _rgb_to_data_uri(raw_rgb) if raw_rgb is not None else None,
        "rawMetrics": raw_metrics,
    }
    inject = f"window.__ORTHO_TILE_EMBED__ = {json.dumps(payload, ensure_ascii=False)};"
    marker = "/*__ORTHO_TILE_EMBED__*/"
    if marker in html_text:
        html_text = html_text.replace(marker, inject, 1)
    html_out.parent.mkdir(parents=True, exist_ok=True)
    html_out.write_text(html_text, encoding="utf-8")


def write_cross_guide(rolled_rgb: np.ndarray, out_path: Path, band_ratio: float, axis: str = "xy") -> None:
    h, w, _ = rolled_rgb.shape
    cy, cx = h // 2, w // 2
    band_half = max(32, int(round(min(h, w) * band_ratio)))
    arr = np.clip(np.rint(rolled_rgb), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    draw = ImageDraw.Draw(img)
    # Dashed outer boundary of editable cross band
    c_band = (70, 200, 255)
    c_seam = (255, 92, 92)
    if "x" in axis:
        band = band_half if axis == "xy" else single_band(w, band_ratio)
        draw.rectangle([(cx - band, 0), (cx + band, h - 1)], outline=c_band, width=2)
        draw.line([(cx, 0), (cx, 28)], fill=c_seam, width=3)
        draw.line([(cx, h - 28), (cx, h)], fill=c_seam, width=3)
    if "y" in axis:
        band = band_half if axis == "xy" else single_band(h, band_ratio)
        draw.rectangle([(0, cy - band), (w - 1, cy + band)], outline=c_band, width=2)
        draw.line([(0, cy), (28, cy)], fill=c_seam, width=3)
        draw.line([(w - 28, cy), (w, cy)], fill=c_seam, width=3)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="JPEG", quality=92)


def write_cross_mask(shape_hw: Tuple[int, int], out_path: Path, band_ratio: float, axis: str = "xy") -> None:
    h, w = shape_hw
    cy, cx = h // 2, w // 2
    band_half = max(32, int(round(min(h, w) * band_ratio)))
    mask = np.zeros((h, w), dtype=np.uint8)
    if "x" in axis:
        band = band_half if axis == "xy" else single_band(w, band_ratio)
        mask[:, cx - band : cx + band] = 255
    if "y" in axis:
        band = band_half if axis == "xy" else single_band(h, band_ratio)
        mask[cy - band : cy + band, :] = 255
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(mask, mode="L").save(out_path, format="PNG")


# ---------------------------------------------------------------------------
# Subcommand Handlers
# ---------------------------------------------------------------------------

def print_report(report, args):
    if not args.summary:
        print(json.dumps(report, indent=2))
        return
    metrics = report.get("final") or report["raw_metrics"]
    brief = {"axis": args.axis, "verdict": metrics["verdict"]}
    brief["seam_ratio"] = {axis: metrics[f"seam_ratio_{axis}"] for axis in args.axis}
    if metrics.get("geometry"):
        geometry = metrics["geometry"]
        brief["geometry"] = geometry["verdict"]
        if geometry["failures"]:
            brief["failures"] = geometry["failures"][:4]
            brief["failure_count"] = len(geometry["failures"])
    if "anchor_correlation" in report:
        brief["anchor_correlation"] = report["anchor_correlation"]
    if report.get("out_rolled"):
        brief["out_rolled"] = report["out_rolled"]
    if getattr(args, "report", None):
        brief["report"] = args.report
    print(json.dumps(brief, separators=(",", ":")))


def save_report(report, destination):
    if destination:
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


def finish_audit(args, report, final_rgb, raw_rgb, title):
    final_metrics = report["final"]
    raw_metrics = report.get("raw")
    save_report(report, args.report)
    if args.proof:
        render_proof_sheet(final_rgb, final_metrics, Path(args.proof), raw_rgb=raw_rgb, raw_metrics=raw_metrics)
    if args.html:
        export_html_inspector(Path(args.html), final_rgb, final_metrics, raw_rgb, raw_metrics, title)
    print_report(report, args)
    return int((args.grid_spec is not None or args.axis != "xy") and final_metrics["verdict"] != "PASS")


def cmd_prepare_cross(args: argparse.Namespace) -> int:
    raw = load_working_rgb(Path(args.input), args.size, args.axis)
    raw_metrics = audit_tile(raw, args.grid_spec, args.axis)
    h, w, _ = raw.shape
    if args.axis == "xy":
        source = detrend_lighting(raw, luma_strength=args.detrend_luma, chroma_strength=args.detrend_chroma)
        rolled = np.roll(source, (h // 2, w // 2), axis=(0, 1))
    else:
        dim = 1 if args.axis == "x" else 0
        rolled = np.roll(raw, raw.shape[dim] // 2, axis=dim)
    save_rgb(rolled, Path(args.out_rolled))
    if args.out_mask:
        write_cross_mask((h, w), Path(args.out_mask), args.band_ratio, args.axis)
    if args.out_guide:
        write_cross_guide(rolled, Path(args.out_guide), args.band_ratio, args.axis)

    report = {"stage": "prepare-cross", "raw_metrics": raw_metrics, "out_rolled": args.out_rolled}
    save_report(report, args.report)
    print_report(report, args)
    return int(args.grid_spec is not None and raw_metrics["geometry"]["verdict"] != "PASS")


def cmd_fuse_cross(args: argparse.Namespace) -> int:
    rolled = load_rgb(Path(args.rolled))
    h, w, _ = rolled.shape
    healed = load_rgb(Path(args.healed), target_size=w if w == h else None)
    if healed.shape[:2] != (h, w):
        healed = np.asarray(
            Image.fromarray(np.clip(np.rint(healed), 0, 255).astype(np.uint8)).resize(
                (w, h), Image.Resampling.LANCZOS
            ),
            dtype=np.float32,
        )

    if args.axis == "xy":
        final_rgb, anchor_corr = fuse_cross_edit(rolled, healed, args.band_ratio, args.core_ratio)
    else:
        final_rgb, anchor_corr = fuse_single_edit(rolled, healed, args.axis, args.band_ratio, args.core_ratio)
    save_rgb(final_rgb, Path(args.out))
    final_rgb = load_rgb(Path(args.out))

    raw_rgb = load_rgb(Path(args.compare_raw), target_size=w if w == h else None) if args.compare_raw else None
    raw_metrics = audit_tile(raw_rgb, args.grid_spec, args.axis) if raw_rgb is not None else None
    final_metrics = audit_tile(final_rgb, args.grid_spec, args.axis)

    report = {
        "mode": "Mode A (AI Cross-Heal + Perimeter Lock)" if args.axis == "xy" else "Mode A (AI Strip Heal)",
        "anchor_correlation": round(anchor_corr, 4),
        "raw": raw_metrics,
        "final": final_metrics,
    }
    return finish_audit(args, report, final_rgb, raw_rgb, f"Ortho-Tile QA — {Path(args.out).name}")


def cmd_heal_offline(args: argparse.Namespace) -> int:
    raw = load_working_rgb(Path(args.input), args.size, args.axis)
    raw_metrics = audit_tile(raw, args.grid_spec, args.axis)
    if args.axis != "xy":
        final_rgb = heal_single_wrap(raw, args.axis, args.edge_band)
    else:
        detrended = detrend_lighting(raw, luma_strength=args.detrend_luma, chroma_strength=args.detrend_chroma)
        h, w, _ = detrended.shape
        cy, cx = h // 2, w // 2
        band_half = max(32, int(round(min(h, w) * args.band_ratio)))
        core_half = max(16, int(round(band_half * 0.45)))
        rolled = np.roll(detrended, (cy, cx), axis=(0, 1))
        healed_h = quilt_horizontal_seam(rolled, band_half=band_half, core_half=core_half)
        healed_hv = quilt_vertical_seam(healed_h, band_half=band_half, core_half=core_half)
        final_rgb = np.roll(healed_hv, (-cy, -cx), axis=(0, 1))
        m_check = audit_tile(final_rgb)
        if m_check["max_edge_luma_drift"] > 4.0 or m_check["vignette_delta"] > 5.0:
            final_rgb = detrend_lighting(final_rgb, luma_strength=0.45, chroma_strength=0.25)

    save_rgb(final_rgb, Path(args.out))
    final_rgb = load_rgb(Path(args.out))
    final_metrics = audit_tile(final_rgb, args.grid_spec, args.axis)
    report = {
        "mode": "Mode B (Offline Toroidal Min-Cut Quilting)" if args.axis == "xy" else "Offline Single-Axis Edge Correction",
        "raw": raw_metrics,
        "final": final_metrics,
    }
    return finish_audit(args, report, final_rgb, raw, f"Ortho-Tile Offline QA — {Path(args.out).name}")


def cmd_audit(args: argparse.Namespace) -> int:
    tile = load_rgb(Path(args.input))
    h, w, _ = tile.shape
    final_metrics = audit_tile(tile, args.grid_spec, args.axis)
    raw_rgb = load_rgb(Path(args.compare_raw), target_size=w if w == h else None) if args.compare_raw else None
    raw_metrics = audit_tile(raw_rgb, args.grid_spec, args.axis) if raw_rgb is not None else None

    report = {
        "mode": "Standalone Audit",
        "raw": raw_metrics,
        "final": final_metrics,
    }
    return finish_audit(args, report, tile, raw_rgb, f"Ortho-Tile Audit — {Path(args.input).name}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Ortho-Tile one-axis and four-way texture pipeline")
    sub = p.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("prepare-cross", help="Roll the selected axes to expose their seams for editing")
    pc.add_argument("--in", dest="input", required=True)
    pc.add_argument("--out-rolled", required=True)
    pc.add_argument("--out-mask", default=None)
    pc.add_argument("--out-guide", default=None)
    pc.add_argument("--report", help="Save the complete preflight diagnostics to JSON")
    pc.add_argument("--size", type=int, help="XY square size (default 1024), or longest edge for single-axis resizing")
    pc.add_argument("--detrend-luma", type=float, default=0.90)
    pc.add_argument("--detrend-chroma", type=float, default=0.65)
    pc.add_argument("--band-ratio", type=float, default=0.24)
    pc.set_defaults(func=cmd_prepare_cross)

    fc = sub.add_parser("fuse-cross", help="Fuse a repaired center seam or cross, then unroll")
    fc.add_argument("--rolled", required=True)
    fc.add_argument("--healed", required=True)
    fc.add_argument("--out", required=True)
    fc.add_argument("--compare-raw", default=None)
    fc.add_argument("--proof", default=None)
    fc.add_argument("--report", default=None)
    fc.add_argument("--html", default=None)
    fc.add_argument("--band-ratio", type=float, default=0.24)
    fc.add_argument("--core-ratio", type=float, default=0.11)
    fc.set_defaults(func=cmd_fuse_cross)

    ho = sub.add_parser("heal-offline", help="Correct single-axis edge bands or quilt XY seams")
    ho.add_argument("--in", dest="input", required=True)
    ho.add_argument("--out", required=True)
    ho.add_argument("--size", type=int, help="XY square size (default 1024), or longest edge for single-axis resizing")
    ho.add_argument("--edge-band", type=int, default=8, help="Single-axis offline correction width per edge, in pixels")
    ho.add_argument("--proof", default=None)
    ho.add_argument("--report", default=None)
    ho.add_argument("--html", default=None)
    ho.add_argument("--detrend-luma", type=float, default=0.90)
    ho.add_argument("--detrend-chroma", type=float, default=0.65)
    ho.add_argument("--band-ratio", type=float, default=0.22, help="Donor band ratio for the XY repair")
    ho.set_defaults(func=cmd_heal_offline)

    au = sub.add_parser("audit", help="Audit an existing texture and generate proof sheet / HTML")
    au.add_argument("--in", dest="input", required=True)
    au.add_argument("--compare-raw", default=None)
    au.add_argument("--proof", default=None)
    au.add_argument("--report", default=None)
    au.add_argument("--html", default=None)
    au.set_defaults(func=cmd_audit)

    for command in (pc, fc, ho, au):
        command.add_argument("--axis", choices=("xy", "x", "y"), default="xy", help="Repeat and check these axes (default: xy)")
        command.add_argument("--summary", action="store_true", help="Print brief JSON; --report still writes full diagnostics")
        command.add_argument(
            "--grid", choices=("joints", "openings", "staggered"), help="Select a required geometry check"
        )
        command.add_argument(
            "--grid-size", type=int, nargs=2, metavar=("COLUMNS", "ROWS"), help="Number of grid periods on X and Y"
        )
        command.add_argument(
            "--grid-phase", type=float, nargs=2, metavar=("X", "Y"),
            help="First feature center on each axis, in periods from the tile edge (default: 0.5 0.5)",
        )

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if getattr(args, "size", None) is not None and args.size < 2:
        parser.error("--size must be at least 2")
    if getattr(args, "edge_band", 1) < 1:
        parser.error("--edge-band must be positive")
    if args.grid:
        if args.grid_size is None or min(args.grid_size) < 1:
            parser.error("--grid requires --grid-size COLUMNS ROWS with positive integers")
        phase = (0.5, 0.5) if args.grid_phase is None else args.grid_phase
        if not all(0 <= value < 1 for value in phase):
            parser.error("--grid-phase values must be at least 0 and less than 1")
        args.grid_spec = GridSpec(args.grid, *args.grid_size, *phase)
    else:
        if args.grid_size is not None or args.grid_phase is not None:
            parser.error("--grid-size and --grid-phase require --grid")
        args.grid_spec = None
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
