# Ortho-Tile — Anti-Pseudo-Seamless Prompt Framework & Style Matrix

Use this modular prompt architecture whenever generating raw base textures for **ortho-tile** (`prepare-cross` / `fuse-cross` / `heal-offline`). These prompts are engineered to maximize orthographic flatness, uniform shadowless lighting, and homogeneous element density so toroidal wrapping requires minimal distortion.

---

## 1. The 6-Slot Anti-Pseudo-Seamless Prompt Formula

Assemble every generation prompt in this exact order:

```text
[1. ORTHOGRAPHIC PROJECTION LOCK]
[2. FLAT OVERCAST LIGHTING LOCK]
[3. ART STYLE & BRUSHWORK]
[4. MATERIAL SUBJECT & FREQUENCY BALANCE]
[5. EDGE CONTINUITY & ANTI-HERO RULES]
[6. EXPLICIT EXCLUSIONS]
```

### Copy-Paste Master Skeleton

```text
[1. ORTHOGRAPHIC PROJECTION LOCK]
Strict 90-degree straight-down orthographic nadir view, 1:1 square flat game texture tile covering a uniform [WORLD_SIZE, e.g., 2m x 2m] surface. Camera perfectly perpendicular to the ground plane with zero perspective distortion, zero tilt, and zero horizon.

[2. FLAT OVERCAST LIGHTING LOCK]
100% flat, shadowless, diffuse overcast ambient illumination evenly distributed across the entire canvas. Uniform exposure and white balance from center to every corner; zero directional sunlight, zero long cast shadows, zero bright hotspot, zero edge darkening or radial vignette.

[3. ART STYLE & BRUSHWORK]
[STYLE_BLOCK — pick from Section 2].

[4. MATERIAL SUBJECT & FREQUENCY BALANCE]
[MATERIAL_BLOCK — pick or adapt from Section 3, specifying primary base, secondary accents, micro-grain, and exact palette].

[5. EDGE CONTINUITY & ANTI-HERO RULES]
Homogeneous, balanced element distribution and consistent feature scale from the exact center all the way to all four outer edges. Elements near borders maintain natural spacing without shrinking, curving inward, or fading out. NO central focal point, NO hero rock/leaf cluster, NO large bald empty patch, and NO sweeping diagonal branch or crack that draws the eye.

[6. EXPLICIT EXCLUSIONS]
No borders, no frames, no margins, no depth-of-field blur, no lens vignette, no text, no watermarks, no 3D showcase sphere/cube, no specular glare.
```

---

## 2. Art Style Presets (`[STYLE_BLOCK]`)

| Art Direction | Ready-to-Use `[STYLE_BLOCK]` | Best For |
|---|---|---|
| **Stylized Painterly** *(Default)* | `Hand-painted stylized RPG environment texture (inspired by Genshin Impact, Breath of the Wild, and stylized fantasy terrain art), crisp expressive gouache brushwork, readable layered color shapes, clean form definition without muddy photo noise` | Stylized 3D RPGs, adventure terrain, cozy sims, MOBA floors |
| **Photorealistic PBR Albedo** | `High-resolution raw PBR albedo diffuse scan texture, ultra-crisp natural surface micro-detail, baked-in ambient occlusion strictly limited to tiny micro-crevices only, true matte base-color reflectance without specular reflections` | Unreal/Unity realistic terrain, architectural surfaces, rock/soil |
| **Anime / Ghibli Cel** | `Lush hand-painted anime background texture (Studio Ghibli / Makoto Shinkai ground-plane aesthetic), harmonious cel-painterly leaf silhouettes, soft warm-cool hue variation inside foliage clusters, crisp clean edges` | Anime RPGs, stylized top-down adventures, visual novel maps |
| **Crisp 2D Pixel Art** | `Crisp 16-bit/32-bit top-down RPG pixel art ground tile, clean pixel clusters with controlled 4-to-6-color ramps per material, subtle hue-shifted dithering, zero sub-pixel blur or anti-aliased smears` | Top-down 2D pixel RPGs, roguelikes, retro builders *(use nearest-neighbor scaling)* |
| **Hand-Inked Comic / Graphic** | `Stylized graphic-novel hand-inked surface texture, subtle fine `#1A1D24` ink contour accents around major shapes, flat cel color blocks with light cross-hatching grain, crisp print-ready contrast` | Indie comic-shaded games, Hades/Borderlands-inspired arenas |

---

## 3. Material Family Recipes (`[MATERIAL_BLOCK]`)

### Stochastic Organic Materials (Optimal for Mode A + Mode B)

1. **Autumn-Leaf Meadow / Forest Grass:**
   > Lush muted autumn olive-emerald and sage grass tufts interspersed with soft mossy turf, evenly scattered with crisp hand-painted fallen maple, oak, and birch leaves in burnt crimson (`#B83A24`), warm ochre gold (`#D99B26`), amber orange (`#D66424`), and russet brown (`#7A4326`), plus tiny clover sprigs and occasional small matte pebbles. Balanced 65% grass base / 35% fallen leaves.
2. **Dirt, Gravel & Cracked Earth:**
   > Packed loamy woodland soil mixed evenly with fine sand grains, small rounded pebbles (`1–4 cm` scale), tiny dry root fibers, and subtle micro-cracks. Balanced low-contrast mineral variation in warm umber, taupe, and slate grey without large rocks or puddles.
3. **Snow, Sand & Ash Dunes:**
   > Soft wind-swept fine snow (or dry desert sand) with gentle uniform micro-ripples oriented consistently, subtle grain sparkle, and tiny scattered frost/pebble flecks. Extremely uniform macro value so large terrain expanses never show dark bands.

### Structured & Periodic Materials (Require Integer Grid Alignment)

> **Critical Rule for Structured Materials:** Random AI bricks or planks fail `3x3` tiling unless rows and columns divide cleanly across `W` and `H`. Always specify **exact integer row/column counts** aligned strictly horizontally (`0°`) or vertically (`90°`).

4. **Cobblestone / Flagstone Pavement (Semi-Structured):**
   > Evenly laid weathered granite cobblestones of consistent medium size (`~6–8` stones across width and height) separated by recessed dark-grey mortar joints, uniform matte stone finish with subtle moss specks strictly inside crevices. Zero giant keystone slabs.
5. **Brick / Masonry Wall (Structured Periodic):**
   > Exactly `8` horizontal staggered running-bond brick courses stacked strictly parallel to the top and bottom edges (`0.0°` rotation, zero tilt), `4` bricks wide per course, uniform weathered terracotta clay bricks with consistent thin mortar lines aligned cleanly to wrap across opposite edges.
6. **Wood Planks / Decking (1D Structured):**
   > Exactly `6` equal-width horizontal timber planks running strictly parallel from left edge to right edge (`0°` tilt), subtle fine wood grain, small tight knots, and crisp dark seam grooves between planks. Staggered vertical plank butt-joints kept clean and crisp.

---

## 4. Cross-Model Adaptation Matrix

| Model / Tool | Built-in Tiling Support | How to Adapt Prompts |
|---|---|---|
| **Gemini / Nano Banana (Image Gen & Edit)** | No native `--tile` flag | Pair the **6-Slot Prompt** with `ortho_tile_pipeline.py` **Mode A**: `prepare-cross` -> edit `rolled_cross.png` with the Mode A Cross-Heal Prompt -> `fuse-cross`. |
| **Midjourney** | `--tile` parameter | Still use Slots 1, 2, 5, 6! Even `--tile` often produces directional lighting drift and hero polka-dots; run `audit` + `detrend_lighting` (`heal-offline` or `audit`) to verify `3x3` flatness. |
| **Flux / SDXL / ComfyUI** | Circular padding Conv2D / Seamless LoRA | Use the 6-Slot Prompt to prevent perspective tilt and vignette, which circular convolutions alone cannot fix; run `audit` to verify `vignette_delta <= 10.0`. |
| **GPT Image / DALL-E** | No native `--tile` flag | Use **Mode A** (`prepare-cross` -> edit `rolled_cross.png` -> `fuse-cross`) or **Mode B** (`heal-offline`) on stochastic materials. |

---

## 5. Mode A Prompt: Center-Cross Heal Edit (`rolled_cross.png` -> `healed_cross.png`)

When editing `rolled_cross.png` (generated by `ortho_tile_pipeline.py prepare-cross`), pass `rolled_cross.png` as the input image and use this exact edit prompt:

```text
Edit the provided image to seamlessly heal ONLY the visible straight horizontal seam line running across the vertical center (y = 50%) and the straight vertical seam line running down the horizontal center (x = 50%), which form a '+' cross in the middle of the image.

CRITICAL PRESERVATION & HEALING RULES:
1. Keep all four outer corners and outer perimeter regions completely unchanged in layout, color, texture density, and exact pixel placement.
2. Along the central '+' cross band only, naturally blend, complete, and reconnect any cut-off [SUBJECT_ELEMENTS, e.g., grass tufts, fallen autumn leaves, moss patches] so there is zero straight line, zero sharp cutoff, and zero blurry smudge.
3. Match the exact [STYLE_NAME, e.g., hand-painted stylized RPG brushwork], element scale, color palette, and 100% flat shadowless overcast lighting of the surrounding quadrants.
4. Do NOT add frames, borders, text, or directional shadows. Keep the surface strictly 90-degree orthographic top-down.
```

---

## 6. Worked Example: Painterly Stylized Autumn-Leaf Grass

This exact prompt generated the verified showcase in `examples/autumn-leaf-grass/`:

```text
Strict 90-degree straight-down orthographic nadir view, 1:1 square flat game texture tile covering a uniform 2m x 2m meadow ground patch. Camera perfectly perpendicular to the ground plane with zero perspective distortion, zero tilt, and zero horizon.

100% flat, shadowless, diffuse overcast ambient illumination evenly distributed across the entire canvas. Uniform exposure and white balance from center to every corner; zero directional sunlight, zero cast shadows, zero bright hotspot, zero edge darkening or radial vignette.

Hand-painted stylized RPG environment texture (inspired by Genshin Impact and Breath of the Wild painterly terrain art), crisp expressive gouache brushwork, readable layered leaf and grass shapes, clean form definition without muddy photo noise.

Lush muted autumn olive-emerald and sage grass blades interspersed with soft mossy meadow turf, evenly scattered with crisp hand-painted fallen maple, oak, and birch leaves in burnt crimson (#B83A24), warm ochre gold (#D99B26), amber orange (#D66424), and russet brown (#7A4326), plus tiny clover sprigs and occasional subtle matte pebbles. Balanced density (~65% autumn grass turf, ~35% scattered fallen leaves).

Homogeneous, balanced element distribution and consistent small-to-medium leaf scale from the exact center all the way to all four outer edges. Elements near borders maintain natural spacing without shrinking or fading out. NO central focal point, NO big pile of leaves, NO large bald dirt patch, NO sweeping diagonal twigs or branches.

No borders, no frames, no margins, no depth-of-field blur, no lens vignette, no text, no watermarks, no specular glare.
```
