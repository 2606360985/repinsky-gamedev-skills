---
name: ortho-tile
description: >-
  Generate, repair, and verify one-axis and four-way tileable game textures (两方连续、四方连续). Check the pitch, boundary phase, and continuity of aligned and half-offset staggered grids.
---

# Ortho-Tile

## Choose the repeat and pattern

- `--axis xy` (default) repeats both axes. `--axis x` joins left/right and `--axis y` joins top/bottom. For a single-axis strip, preserve the artist's trimming on the non-repeating sides.
- For aligned dark joints or openings, pass `--grid joints|openings --grid-size COLUMNS ROWS`. For half-offset horizontal courses, use `--grid staggered --grid-size COLUMNS ROWS`. The first course is A and the next is B. Use an even number of courses when Y repeats so the last B joins the first A.
- Set `--grid-phase X Y` when feature centers differ from the default half pitch. For straight course boundaries or first-course joint centers on the edge, the corresponding phase is `0`. Use the same grid and axis settings from base through final audit. Inspect other topologies against their intended layout in the repeated preview.

## Generate and audit before repairing

Build one prompt from the six slots in [prompt-framework.md](references/prompt-framework.md#the-six-slots). Request orthographic geometry, even diffuse lighting, uniform scale, and ordinary detail at the seams. Read only the matching material recipe if more guidance is needed. For periodic materials, specify count, pitch, edge phase and continuous joints or rims. For staggered courses, spell out A/B joint positions and their wrap order. A prompt can guide the geometry, so measure the generated tile before changing it.

```bash
python scripts/ortho_tile_pipeline.py audit --in base.png --axis xy --grid staggered --grid-size 4 6 --grid-phase 0 0 --report base_audit.json --summary
```

Omit grid flags for stochastic surfaces. Use `--summary` for routine runs and inspect only the relevant fields of the full JSON file when diagnosing a failure. If the geometry fails, align or regenerate the base before repairing its tonal seams. A base that passes the audit and the repeated preview can ship directly.

## Repair only when needed

- **One axis, geometry aligned:** `heal-offline --axis x|y --in base.png --out tile.png` applies a tapered endpoint correction in the selected edge bands. Use it when the layout is right and the seam is tonal. The default keeps the source dimensions. Set `--edge-band` to change the correction width.
- **AI repair:** Run `prepare-cross`, edit only the marked center seam or cross, then run `fuse-cross` with matching axis and band settings. Preserve the positions, count and order of structured features. Use a narrow band when joints or openings are already aligned. For the edit prompt, open [the cross repair recipe](references/prompt-framework.md#ai-seam-repair).
- **Two-axis offline repair:** Use `heal-offline --axis xy` when donor strips will preserve the pattern. Min-cut quilting can move individual grooves, so recheck the output geometry before accepting it. Run commands from this skill directory, or use the full path to the script. See [README.md](README.md) for dependencies and command examples.

## Accept the saved tile

Audit the exported image, require PASS on the intended axes and on the requested geometry, and inspect the seam close-up and repeat view. Use `--proof` for a proof sheet and `--html` when interactive review is useful. Preview a `3×3` wall for XY, a `1×3` strip for X, and a `3×1` strip for Y. Check small details and lighting as well as the pattern. For AI fusion require `anchor_correlation >= 0.70` and check the transitions. See the [metric and failure reference](references/seam-math-and-qa.md) for thresholds and the [validation cases](examples/axis-and-staggered-validation.md) for reproducible checks.
