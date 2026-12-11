# 古建灰陶瓦实测提示词

原图使用内置 ImageGen 生成。模式 A 改图以 `rolled_cross.png` 为输入，作为对照保留。

## 六槽生图

```text
[1. Projection] Generate exactly one square top-down game texture of historic Chinese gray earthenware roof tiles, seen straight down perpendicular to the plane of the roof surface: orthographic elevation, perfectly straight horizontal courses, no perspective or changing scale. A 1.2 m square sampled from the uninterrupted middle of an old roof.

[2. Lighting] Flat diffuse overcast light, even exposure across all rows and all corners. Subtle natural contact darkening just underneath individual overlapping ceramic lips. No hard directional light.

[3. Style] Photorealistic environment material, quiet weathered charcoal and slate-gray clay tones, granular matte fired clay with fine pitting, subtle scuffs and understated uneven edges. Broad flat field of tile faces and short lightly curved lower lips. Historically plausible aged unglazed gray clay shingles, no modern metal or colored glaze.

[4. Exact geometry] A running-bond shingle layout of precisely SIX evenly spaced horizontal courses and FOUR tile periods across each course, with a 30 cm horizontal pitch and 20 cm exposed vertical pitch. The six courses in order from top to bottom are A-B-A-B-A-B. Every A course has vertical butt joints at x=0%,25%,50%,75%,100%, creating four whole tiles. Every B course has vertical butt joints at x=12.5%,37.5%,62.5%,87.5%, creating three whole central tiles plus two matching half tiles at the left and right edges. This is an exact half-tile offset. Every tile has the same width, and the same exposed height. Course boundaries are straight, unbroken, and located at y=0%,16.67%,33.33%,50%,66.67%,83.33%,100%. The horizontal overlap lips should be shallow and follow these courses as an ordinary repeating roof pattern.

[5. Tiling and surface variation] The image is a seamless texture swatch cut out of a larger infinite roof field. At left/right, each A row joins its counterpart along a normal narrow vertical joint and each B row's split faces join into one standard-width tile, with the same exposure and edge curve. At top/bottom, the last B course is followed by the first A course of the next swatch, with the identical pitch, overlap direction, and alternate placement. At all four edges use ordinary repeated tiles. Vary surface grain and gray tones a little within tiles, and keep large marks, moss clumps, or distinctive one-off details out of the image.

[6. Exclusions] No ridge, eaves, roof outline, decorative end caps, cylindrical ridges running down the roof, architectural scenery, sky, perspective view, text, border, vignette, wind-blown debris, major damage, highlighted center, or watermark. Return only the seamless square material image.
```

## 模式 A 十字修复

```text
Repair only the narrow plus-shaped joins at the exact middle of the provided square roof-tile texture, y=50% and x=50%. Preserve the original six-course staggered shingle layout, charcoal-gray earthenware color, dimensions, framing and positions of every existing tile and left/right joint.

The horizontal join at y=50% falls at an existing row transition, with the upper tile's curved lip and the next row directly underneath it. Make this one normal, continuous, crisp ceramic overlap of the same shallow depth, contrast and downward direction as the other five row edges. Keep the ends of the vertical butt joints on their existing alternate positions above and below it. The vertical join at x=50% alternates between a real thin butt joint in some rows and the middle of a broad tile face in the other rows. Retain the real joints in their exact positions. Smoothly reconnect the uninterrupted ceramic grain in the tile faces where that center line falls inside a face. Preserve fine grain and lip contours rather than softening the contact edge. Work within 1.5% of the canvas size on either side of those lines. Leave the rest of the image as it is. Keep the orthographic top-down view, six rows, half-tile interleave, and matte flat light. No added joints, rows, borders, text, or debris.
```
