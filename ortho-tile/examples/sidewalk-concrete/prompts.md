# 人行道地砖实测提示词

使用 Codex 内置 ImageGen。两条生图提示词各独立生成一次，未提供参考图。模式 A 的改图输入为 `rolled_cross.png`，未向模型直接提交蒙版。

## 六槽生图

```text
Strict 90-degree straight-down orthographic nadir view. One square 1:1 flat 1024 × 1024 game texture covering a 2 m × 2 m area of a pedestrian sidewalk. View perpendicular to the surface, completely flat projection, axes parallel to the image borders, no perspective, no horizon.

Flat shadowless diffuse overcast illumination. Uniform exposure, neutral white balance and brightness across the entire square, including all four corners. Matte base color, no directional shadows or lighting gradients.

Photorealistic concrete base-color texture with clearly readable joints and natural fine-scale detail, suitable for a physically based game material.

Weathered light warm-gray square precast concrete pavers, each nominally 25 cm wide, in a strictly axis-aligned square stack-bond grid. Exactly eight grid periods per axis and eight narrow straight evenly spaced horizontal and eight vertical grout lines. Center the grout lines at 6.25%, 18.75%, 31.25%, 43.75%, 56.25%, 68.75%, 81.25%, and 93.75% along each axis so the outer edges bisect the outermost pavers and there is no perimeter grout line. Grout intersections form simple right angles across the entire image. Narrow matte mid-gray joints about 5–7 mm wide, very slight natural wear to the concrete edges, fine mineral aggregate and tiny pores on paver faces, subtle low-contrast warm and cool gray variation with no isolated standout slab.

Fill the frame edge to edge at the same scale and density. Opposite edges continue the exact same joint positions, straight lines, paver faces and concrete grain; the two matching half-pavers form one full paver upon repetition. Consistent texture, spacing and tone along all four edges, no prominent stains, chips, clusters or focal point.

No frame, perimeter seam, border, margins, curbs, paving transitions, landscaping, vegetation, tactile paving, debris, large cracks, painted markings, text, watermarks, depth of field, glare, vignette, directional highlights, or 3D material display. Output just the one square texture.
```

## 简短提示词对照

```text
Generate one square 1024 × 1024 seamless tileable photorealistic base-color texture of a warm-gray concrete pedestrian sidewalk, viewed directly from above. The 2 m × 2 m patch has an axis-aligned 8 × 8 grid of 25 cm square concrete pavers, thin gray grout and subtle weathering. Fill the entire image with the paving.
```

## 模式 A 十字修复

```text
Edit the provided image to seamlessly heal ONLY the visible straight horizontal seam line running across the vertical center (y = 50%) and the straight vertical seam line running down the horizontal center (x = 50%), which form a '+' cross in the middle of the image.

CRITICAL PRESERVATION & HEALING RULES:
1. Keep all four outer corners and outer perimeter regions completely unchanged in layout, color, texture density, and exact pixel placement.
2. Along the central '+' cross band only, naturally blend, complete, and reconnect any cut-off concrete paver faces and thin grout joints so there is zero straight repair line, zero sharp cutoff, and zero blurry smudge. Preserve the existing eight evenly spaced grid periods in each axis and the exact joint centerlines; no additional joints or rerouting. Keep the grout straight and the outer halves of the pavers.
3. Match the exact photorealistic matte warm-gray concrete base-color texture, element scale, color palette, and 100% flat shadowless overcast lighting of the surrounding quadrants.
4. Do NOT add frames, borders, text, or directional shadows. Keep the surface strictly 90-degree orthographic top-down. Return the same square framing.
```
