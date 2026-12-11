# Ortho-Tile — Torus Topology, Failure Taxonomy & Quantitative QA Spec

Why AI-generated textures fail tiling checks—and the exact mathematics `ortho_tile_pipeline.py` uses to diagnose and cure every failure mode.

---

## 1. Taxonomy of the 5 Pseudo-Seamless (`伪四方`) Failure Modes

| Failure Mode | Visual Symptom on `3x3` Wall | Root Cause | Quantitative Signature (`audit_report.json`) | Cure |
|---|---|---|---|---|
| **1. Geometric Edge Step** | Sharp straight vertical/horizontal cut lines; sliced leaves, bricks, or stones | Model paints edge-to-edge without toroidal wrap awareness | `seam_ratio_x > 1.25` or `seam_ratio_y > 1.25` | `prepare-cross` -> Mode A `fuse-cross` or Mode B `heal-offline` |
| **2. Illumination Checkerboard** | Repeating dark/bright grid squares across `3x3` even when edges appear blended | Directional sunlight gradient or lens vignette baked into RGB | `max_edge_luma_drift > 8.0` or `vignette_delta > 10.0` | `detrend_lighting` (`poly2` YCbCr surface subtraction) + Slot 2 overcast lock |
| **3. Blurry Feather Cross** | Soft, double-exposed smudge down the center or along borders | Naive linear cross-fade (`alpha = 0.5`) blended conflicting shapes | `seam_sharpness_ratio < 0.75` | DP min-error boundary cuts + narrow multi-band Laplacian pyramid blend |
| **4. Perspective Horizon Band** | Top elements look smaller/denser than bottom elements; repeating horizontal stripe | Camera tilted `< 90°` (`30°–75°` high-angle oblique instead of true nadir) | Vertical frequency/scale mismatch (visible in `proof_sheet.jpg`) | Regenerate enforcing Slot 1 strict 90° orthographic nadir |
| **5. Hero Polka-Dot Pattern** | One bright leaf cluster, giant rock, or diagonal twig repeats in a regular grid | Model placed a focal "hero" composition in center/quadrant | Visually obvious in `3x3` wall despite `PASS` edge metrics | Regenerate enforcing Slot 5 uniform frequency + anti-hero exclusions |

---

## 2. Torus ($T^2$) Boundary Closure Math (`fuse-cross`)

When a raw image $I$ is shifted by $(W/2, H/2)$ into $R$, its original outer edges (`x=0|W-1`, `y=0|H-1`) meet in the central `+` cross (`x = W/2`, `y = H/2`), while the 4 outer corners of $R$ hold the **continuous interior** of $I$.

If an AI editor heals $R \to E$ across the central `+` cross, two subtle traps remain:
1. **Global Drift Trap:** Image editors often shift overall brightness/saturation or slightly move pixels in the outer quadrants. If you blindly unroll $E$, the outer border of $E$ introduces a **brand new seam**!
   - **Fix (Perimeter Lock + Calibration):** `fuse-cross` measures `anchor_correlation` on the 4 outer quadrants (`anchor_mask`), fits a per-channel mean/std + linear plane (`poly1`) calibration to align $E \to E_{\text{cal}}$ onto $R$, and splices $E_{\text{cal}}$ **only** inside the central cross via DP min-error cuts inside the 4 transition bands (`[core_half, band_half]`). The 4 outer quadrants remain 100% locked to $R$.
2. **Cross-Edge Wrap Trap (Segments A & B):** Because the outer edges of the cross arms themselves (`y=0|H-1` inside `|x - W/2| <= band_half`, and `x=0|W-1` inside `|y - H/2| <= band_half`) were edited independently by the AI at the top vs bottom (and left vs right) of $E$, those two short boundary segments (~`2 * band_half` long) would still have a tiny discontinuity after unrolling!
   - **Fix (Localized Segment A & B Closure):** Before unrolling `(-W/2, -H/2)`, `fuse-cross`:
     - Vertically rolls the fused image by `H/2` so **Segment A** sits dead center, quilts a matching interior donor patch over just that short segment using 4-sided DP min-cut + Laplacian blending, and rolls back `-H/2`.
     - Horizontally rolls by `W/2` so **Segment B** sits dead center, quilts a matching interior donor patch over that short segment, and rolls back `-W/2`.
     - Finally unrolls `(-W/2, -H/2)` so **100% of the torus boundary** is mathematically closed!

---

## 3. Quantitative Audit Metrics & Thresholds

All metrics in `audit_report.json` are computed in perceptual floating-point YCbCr (`Y` weighted `1.0`, `Cb/Cr` weighted `0.7`):

1. **`seam_ratio_x` & `seam_ratio_y` (Boundary Jump Ratio):**
   $$\text{seam\_ratio}_x = \frac{\text{mean}(\|\mathbf{C}_{W-1} - \mathbf{C}_0\|_2)}{\text{mean}_{x \in [1, W-1]}(\|\mathbf{C}_x - \mathbf{C}_{x-1}\|_2)}$$
   - `<= 1.25`: **PASS** — Opposite border jump is statistically indistinguishable from normal 1-pixel interior variation.
   - `1.25 – 1.40`: **WARN** — Mild edge discrepancy; inspect `2x2` T-junction carefully.
   - `> 1.40`: **FAIL** — Visible seam line.

2. **`max_edge_luma_drift` (Directional Lighting Drift):**
   $$\max\big(|\bar{Y}_{\text{left }12\%} - \bar{Y}_{\text{right }12\%}|,\; |\bar{Y}_{\text{top }12\%} - \bar{Y}_{\text{bottom }12\%}|\big)$$
   - `<= 8.0` (on `[0, 255]` scale): **PASS** — No directional gradient across `3x3` tiles.
   - `8.0 – 12.0`: **WARN**
   - `> 12.0`: **FAIL** — Checkerboard banding visible on tiled floors.

3. **`vignette_delta` (Radial Exposure Falloff):**
   $$|\bar{Y}_{\text{center }50\%} - \bar{Y}_{\text{outer }20\%\text{ ring}}|$$
   - `<= 10.0`: **PASS** — Flat diffuse illumination.
   - `10.0 – 14.0`: **WARN**
   - `> 14.0`: **FAIL** — Dark/bright ring checkerboard across `3x3` wall.

4. **`seam_sharpness_ratio` (Anti-Blur Cross Check):**
   $$\frac{\text{mean}(\|\nabla Y\|_{\text{seam band }\pm 4\%})}{\text{mean}(\|\nabla Y\|_{\text{interior}})}$$
   - `>= 0.75`: **PASS** — Crisp brushwork/micro-detail preserved right through the seam.
   - `0.65 – 0.75`: **WARN**
   - `< 0.65`: **FAIL** — Blurry cross smear detected.

5. **`anchor_correlation` (Mode A Perimeter Integrity):**
   - Pearson correlation of `Y` between `rolled_cross` and `healed_cross` on the outer 4-quadrant `anchor_mask`.
   - `>= 0.70`: Healthy AI cross-heal (edit preserved outer context).
   - `< 0.50`: Warning—AI drifted or re-imagined the image; inspect transitions closely or fall back to `heal-offline`.

---

## 4. Game Engine Import & Macro-Breakup Tips

- **Texture Wrap Mode:** Always set `Wrap Mode = Repeat` (Unity), `CanvasItem.TEXTURE_REPEAT_ENABLED` / `StandardMaterial3D` repeat (Godot 4), or `Sampler Wrap` (Unreal). **Never** leave `Clamp` enabled—clamping repeats edge pixels and looks like a seam error even on a mathematically perfect tile.
- **Mipmaps & Anisotropic Filtering:** Enable mipmaps + `Aniso Level >= 4` for terrain ground textures to prevent shimmering at shallow grazing camera angles.
- **Pixel Art Exception:** For crisp 2D pixel art tiles, disable bilinear filtering (`FilterMode.Point` / `TEXTURE_FILTER_NEAREST`) and disable mipmaps.
- **Breaking Repetition on Massive Terrains:** Even a mathematically spotless `1024x1024` tile will show subtle grid repetition over a `200m x 200m` open field. In your terrain shader, blend a second UV-rotated/scaled sample (e.g., `UV * 0.37` rotated `37°`) or stochastic hex-tiling / noise-driven tint modulation at `~12–18%` strength.
