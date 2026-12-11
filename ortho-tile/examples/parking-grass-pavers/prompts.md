# 雨后停车位植草砖实测提示词

使用内置 ImageGen。初次生成未输入参考图，十字修复以 `rolled_cross.png` 为编辑输入。

## 六槽生图

```text
Strict 90-degree straight-down orthographic nadir view. One square 1:1 environment texture, 1024×1024 target, representing a level 1.6 m × 1.6 m patch of parking-bay pavement. The camera is perfectly perpendicular, with no perspective, tilt, or horizon.

Even diffuse light under a uniform gray overcast sky just after rain. No directional sunlight, strong shadow, exposure gradient, or corner darkening. Water shows only a soft subdued gray sky tone.

Photorealistic outdoor parking-lot concrete material. Clear, crisp fabric of weathered fine aggregates, matte damp cement, small worn chamfers and dark moist soil. Natural subdued colors, readable at game camera distance.

A heavy-duty cast-concrete grass-paver lattice of EXACTLY 8 columns by 8 rows of recessed square openings. Openings are the same width and centered at 6.25%, 18.75%, 31.25%, 43.75%, 56.25%, 68.75%, 81.25%, 93.75% along each axis. Grid pitch 20 cm, each opening about 12 cm wide. Straight, even, connected load-bearing gray concrete webs between the openings, aligned with the image edges, with very slight wear and quiet mottling. Openings are actual shallow square cavities with a readable rim. About half contain loose tufts of low muted green weeds and a few broadleaf sprouts rooted in dark earth. Around one fifth contain distinct small shallow rain puddles pooled inside their recesses, with a soft gray-blue water surface, a dark wet margin and a few blades of grass at the edge. Remaining openings show moist compacted soil or fine grit. Let the water, weeds and soil form different silhouettes across the openings, spread naturally and without a large cluster. All vegetation and standing water stay inside individual openings, below or only slightly above the concrete rims.

The tiled lattice fills the entire square. Opposite sides match geometrically. Each image edge passes through the middle of a concrete web between cavity rows, leaving approximately 4 cm of unobstructed concrete from the nearest cavity rim to the edge. No cavity, weed blade, puddle, module outline or distinct chip crosses this band. The concrete continues in tone and grain across all four canvas edges, so the two half-width webs join into one normal-width web when repeated. Distribute the grass and puddles quietly across the full grid including near the edges; no central patch or signature puddle.

No curb, asphalt strip, parking paint, text, vehicle, tire tread, framing outline, vignette, glossy sheen across the concrete, blue sky reflection, puddle outside the holes, tall lawn grass, moss-covered concrete, borders, margins or watermark. Return only a single top-down texture square.
```

## 模式 A 十字修复

```text
Edit this provided square texture only to repair the two fine straight joins at x=50% and y=50%. These two joins make a narrow plus sign and run exclusively down the centers of concrete webs. They are fine discontinuities in the gray concrete grain, not holes or grout.

Repair only the gray concrete within about 1.4% of the canvas width on either side of each join. Carry the same fine aggregate texture and damp concrete tone across the lines without blurring them. Preserve all 64 square recesses exactly where they are, with the same edges, shape, puddles, weeds, soil and natural wear. Keep the 8×8 grid, its exact spacing, all outside content, the crop and the square framing. Do not add holes, puddles, stripes, markings, borders, directional shadows or text. Keep the perpendicular top-down orthographic view.
```
