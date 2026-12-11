---
name: ortho-tile
description: >-
  Designs, prompts, toroidally heals, and mathematically verifies true four-way seamless (四方连续) game textures (stylized painterly, PBR realistic, anime/cel, 2D pixel art). Eliminates AI pseudo-seamless (伪四方) artifacts including edge discontinuities, 3x3 illumination checkerboards, severed shapes, and blurry cross-fade smears via a dual-mode pipeline (perimeter-locked AI cross-healing + offline min-cut toroidal quilting). Activate whenever the user asks to generate seamless/tileable textures, build 四方连续 ground/wall/material tiles, fix 伪四方 seams, or inspect 3x3 tiling quality.
---

# Ortho-Tile — True Four-Way Seamless (`四方连续`) Texture Studio

Standard AI image generators paint on a **flat bounded Euclidean rectangle**, not a **torus ($T^2$)**. Simply prompting `"seamless tileable texture"` produces **pseudo-seamless (`伪四方`)** outputs: elements get sliced at borders, directional lighting creates a dark/bright `3x3` checkerboard grid, and naive cross-fade feathering smears an ugly blurry `+` cross through the center.

Paths below (`scripts/...`, `references/...`) are relative to this skill's directory. Never ship a tileable texture you have not verified both mathematically (`audit_report.json` `PASS`) and visually (`proof_sheet.jpg` `2x2` T-junction + `3x3` tiling wall).

---

## 0. First Principles: The 5 Laws Against Pseudo-Seamless Textures

Enforce these five non-negotiable laws on every tileable texture task:

1. **Euclidean Canvas $\neq$ Torus ($T^2$):** Never trust a raw AI output—even with `"seamless"` or `"--tile"`—without running toroidal verification. Opposite edges (`x = 0` vs `x = W-1`, `y = 0` vs `y = H-1`) must match both in geometry and macro luminance.
2. **Strict 90° Orthographic Nadir + Shadowless Overcast Lighting:** Require a dead-flat 90° straight-down camera (`orthographic top-down nadir`), zero perspective tilt or vanishing point, zero directional sunlight or cast shadows, and zero radial vignette. Any camera tilt makes top elements smaller than bottom elements, guaranteeing an unfixable `3x3` horizon band.
3. **Flatten Macro Illumination Before Wrapping:** Before shifting seams, remove low-frequency lighting gradients and radial vignettes using 2D quadratic surface detrending (`poly2`) in YCbCr space. Unlike naive Gaussian high-pass filtering, `poly2` detrending destroys `3x3` illumination checkerboards while preserving rich local color clusters (red maple leaves vs green grass).
4. **Half-Period Toroidal Shift + Perimeter-Locked Cross Healing:** Roll the image by `(W/2, H/2)` so the original outer seam moves to the central `+` cross. Heal **only** that central cross via:
   - **Mode A (AI Cross-Heal + Perimeter Lock — Recommended):** Have an image editor heal the central `+` cross, then run `fuse-cross` to color-calibrate the edit against the untouched outer quadrants, splice via Dynamic Programming (DP) min-error boundary cuts + multi-band Laplacian pyramid blending, and close the two tiny cross-edge wrap segments (`Segment A` & `Segment B`) so 100% of the torus boundary is locked.
   - **Mode B (Offline Min-Cut Toroidal Quilting):** When no image-editing pass is available, run `heal-offline` to replace the horizontal and vertical seam bands using clean interior donor strips bounded by circular DP min-error cuts and Laplacian pyramid blending.
   - **Never** use simple linear cross-fade (`50%` alpha blend) across the seam—that guarantees double-exposed ghosting and a blurry cross.
5. **Prove It Mathematically & Visually:** Every shipped tile must pass quantitative thresholds (`seam_ratio <= 1.25`, `max_edge_luma_drift <= 8.0`, `vignette_delta <= 10.0`, `seam_sharpness_ratio >= 0.75`) AND pass eye inspection on the magnified `2x2` T-junction and `3x3` tiling wall.

---

## 1. Workflow & Producer Alignment Protocol

```text
1. Align Spec ─▶ 2. Generate Raw Base ─▶ 3. prepare-cross ─▶ 4. Mode A (AI Heal + fuse-cross) OR Mode B (heal-offline) ─▶ 5. Visual & Math Done Gate
```

### Step 1: Align Material, Style & Structure First
Before writing prompts, clarify or confirm 4 parameters with the user (offering sensible defaults):

1. **Art Style Direction:** Match the target game (`Stylized Painterly`, `Photorealistic PBR`, `Anime / Ghibli Cel`, `Crisp 2D Pixel Art`, or `Hand-Inked Comic`) using [references/prompt-framework.md](./references/prompt-framework.md).
2. **Material Topology Class:**
   - **Stochastic Organic** (grass, autumn leaves, forest floor, dirt, gravel, sand, snow, rough rock): Ideal for freeform DP min-cut quilting and organic cross-healing.
   - **Structured / Periodic** (brick walls, roof tiles, cobblestones, wood planks, fabric weave): Must specify **exact integer row/column counts** in the prompt (e.g., `8 staggered brick courses`, `6 vertical planks`) so patterns divide evenly across `W` and `H`.
3. **Physical Scale & Density:** Define world coverage (e.g., `2m x 2m` ground patch) and forbid large "hero" clusters, giant rocks, or lone focal twigs that turn into distracting polka dots across a `3x3` terrain.
4. **Resolution & Pipeline Mode:** Default `1024x1024` (or `512x512` / `2048x2048`) with **Mode A** (AI Cross-Heal + Perimeter Lock) and **Mode B** (`heal-offline`) verified as fallback.

---

## 2. Anti-Pseudo-Seamless Prompt Framework

Build every base generation prompt from the **6-Slot Formula** documented in full in [references/prompt-framework.md](./references/prompt-framework.md):

```text
[1. ORTHOGRAPHIC PROJECTION LOCK]
+ [2. FLAT OVERCAST LIGHTING LOCK]
+ [3. ART STYLE & BRUSHWORK]
+ [4. MATERIAL SUBJECT & FREQUENCY BALANCE]
+ [5. EDGE CONTINUITY & ANTI-HERO RULES]
+ [6. EXPLICIT EXCLUSIONS]
```

Key rules when authoring prompts:
- **Never** ask for `"3D isometric angle"`, `"dramatic golden hour lighting"`, `"depth of field"`, or `"centered composition"`.
- Explicitly ban **focal points, hero objects, vignettes, borders, frames, watermarks, and directional cast shadows**.
- Stress **uniform texture density from the exact center out to all four outer edges** so `detrend_lighting` and `prepare-cross` start from clean, distortion-free geometry.

---

## 3. Dual-Mode True-Seamless Pipeline (`scripts/ortho_tile_pipeline.py`)

Requires Python 3 + `Pillow` + `numpy`:

### Step A: Prepare Half-Period Rolled Cross (`prepare-cross`)
Detrends macro illumination (`poly2` in YCbCr), rolls `(W/2, H/2)` so outer borders become the central `+` cross, and saves a guide preview + cross mask:

```bash
python "<SKILL_DIR>/scripts/ortho_tile_pipeline.py" prepare-cross \
  --in raw_base.png \
  --size 1024 \
  --out-rolled work/rolled_cross.png \
  --out-mask work/cross_mask.png \
  --out-guide work/rolled_guide.jpg
```

### Step B1 (Mode A — Recommended): AI Cross-Heal + Perimeter Lock (`fuse-cross`)
1. Send `work/rolled_cross.png` to your image-editing model with the **Center-Cross Heal Edit Prompt** from [references/prompt-framework.md](./references/prompt-framework.md), instructing it to heal **only** the visible central `+` horizontal and vertical seams while keeping the four outer quadrants unchanged.
2. Run `fuse-cross` to anchor color/exposure to the outer quadrants, cut along DP min-error boundaries, close wrap Segments A & B, unroll `(-W/2, -H/2)`, and generate all QA artifacts:

```bash
python "<SKILL_DIR>/scripts/ortho_tile_pipeline.py" fuse-cross \
  --rolled work/rolled_cross.png \
  --healed work/healed_cross.png \
  --compare-raw raw_base.png \
  --out out/final_tile.png \
  --proof out/proof_sheet.jpg \
  --report out/audit_report.json \
  --html out/tile_inspector_demo.html
```

### Step B2 (Mode B — Offline Fallback): Zero-API Min-Cut Quilting (`heal-offline`)
When no AI image-edit pass is available (or for fast batch iteration on stochastic materials), heal both toroidal seams directly in Python:

```bash
python "<SKILL_DIR>/scripts/ortho_tile_pipeline.py" heal-offline \
  --in raw_base.png \
  --size 1024 \
  --out out/final_tile.png \
  --proof out/proof_sheet.jpg \
  --report out/audit_report.json \
  --html out/tile_inspector_demo.html
```

### Standalone Audit & Interactive HTML Inspector
Audit any existing texture or inspect interactively in a browser with [scripts/tile_inspector.html](./scripts/tile_inspector.html):

```bash
python "<SKILL_DIR>/scripts/ortho_tile_pipeline.py" audit \
  --in out/final_tile.png \
  --compare-raw raw_base.png \
  --proof out/proof_sheet.jpg \
  --report out/audit_report.json \
  --html out/tile_inspector_demo.html
```

---

## 4. Done Gate (Mandatory Verification Checklist)

Before delivering any texture, verify **every** item in `audit_report.json` and `proof_sheet.jpg` (see [references/seam-math-and-qa.md](./references/seam-math-and-qa.md) for metric formulas):

- [ ] **Quantitative Seam Continuity:** `seam_ratio_x <= 1.25` AND `seam_ratio_y <= 1.25` (pixel jump across `x=0|W-1` and `y=0|H-1` is indistinguishable from interior step noise).
- [ ] **Macro Lighting Flatness:** `max_edge_luma_drift <= 8.0` AND `vignette_delta <= 10.0` (eliminates `3x3` checkerboard brightness bands).
- [ ] **Zero Blurry Cross Smear:** `seam_sharpness_ratio >= 0.75` (high-frequency detail along the healed seam matches interior texture crispness).
- [ ] **Perimeter Lock Integrity (Mode A):** `anchor_correlation >= 0.70` (confirms the AI edit respected the layout instead of hallucinating a different image).
- [ ] **Visual `2x2` T-Junction Inspection:** Open `proof_sheet.jpg` and inspect the magnified `2x2` center intersection—no visible crosshair line, no cut-off leaves/stones, and no ghosted double shapes.
- [ ] **Visual `3x3` Tiling Wall Inspection:** Inspect the `3x3` panel in `proof_sheet.jpg`—uniform value distribution with zero dark corner grid and zero distracting polka-dot "hero" repetition.

---

## 5. Lessons & Pitfalls

| Mistake | Why It Fails | Rule |
|---|---|---|
| Prompting `"seamless tileable"` and shipping raw AI output | Models paint locally coherent edges that fail globally across opposite borders (`seam_ratio > 2.5`) | Always run `prepare-cross` -> `fuse-cross` (or `heal-offline`) and check `audit_report.json` |
| Healing seams with linear alpha feathering / soft brush erase | Averages mismatched leaves/stones into a translucent blurry `+` cross (`seam_sharpness_ratio < 0.6`) | Use DP min-error boundary cuts + multi-band Laplacian blending so edges route cleanly around objects |
| Running AI edit on `rolled_cross.png` and unrolling directly without `fuse-cross` | AI re-samples the entire canvas subtly, introducing a **brand new** seam along the outer border and slight exposure shift | Always lock the 4 outer quadrants via `fuse-cross`, calibrate color/luma, and close wrap Segments A & B |
| Using Gaussian high-pass filtering to fix uneven lighting | Destroys rich regional color variation (turns stylized grass + red leaf patches into flat monochrome mush) | Use low-order `poly2` surface detrending (`detrend_lighting`) in YCbCr so macro drift vanishes while local hues stay vivid |
| Including a bright yellow flower cluster or big twig in a tileable ground prompt | Repeats like an obvious wallpaper stamp every `1024px` across a `3x3` floor | Enforce uniform medium/small frequency balance and ban focal hero props in Slot 5 |
