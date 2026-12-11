# 雨后停车位植草砖实测

选用 [1024×1024 成品纹理](mode_a/tile.png)。写实正交俯视，按 1.6 m × 1.6 m 的铺装模块设计，横纵各 8 孔。保留混凝土、孔壁、湿土、杂草和不同位置的浅水洼。积水观感已绘入 RGB 纹理。

## 实测结果

| 处理 | 接缝跳跃比 X / Y | 最大边缘亮度差 | 数值审计 | 内部孔距中位数 X / Y | 跨拼接边孔距 X / Y | 平铺检查 |
|---|---:|---:|---|---:|---:|---|
| 原图缩放 | 1.2155 / 1.1416 | 5.604 | PASS | 123 / 127.5 px | 164 / 153 px | 混凝土边带周期性变宽 |
| 校正网格 | 1.4851 / 1.2201 | 5.635 | FAIL | 128.5 / 128 px | 127.5 / 129 px | 格距已校正，混凝土颗粒有拼接跳变 |
| 校正网格 + 模式 A 窄带融合 | 0.8917 / 0.8934 | 0.675 | PASS | 128 / 128.5 px | 128.5 / 129.5 px | 方孔完整，砖肋连续，2×2、3×3 目视通过 |
| 校正网格 + 模式 B 离线拼接 | 0.9075 / 0.9336 | 2.676 | PASS | 128.5 / 129 px | 135.5 / 141 px | 局部方孔被切开或错位，目视淘汰 |

各版本均按 1024×1024 比较。孔距通过对灰度低于 95 的像素做行列投影估算，将 11 像素滑动平均后覆盖率大于 0.37、宽度大于 36 像素的区间中点视为孔中心。原始 1254×1254 生图的横向跨边界孔距约 201 像素，内部约 150 像素。模式 A 以保存后的 PNG 独立复核指标为准，融合阶段得到外围相关系数 0.8634，成品接缝锐度比 0.9045。模式 B 的数值取自管线报告。

[原图质检](direct/proof_sheet.jpg) · [模式 B 质检](mode_b/proof_sheet.jpg) · [成品质检](mode_a/proof_sheet.jpg) · [交互平铺](mode_a/tile_inspector.html)

## 对 Skill 的结论

- 六槽提示词让材质、孔洞数量和孔内内容都落到了同一张图上。精确孔距和边界相位仍需要测量。原图的数值 PASS 漏掉了额外宽的混凝土边带。
- 先校正周期，再把 Mode A 的融合带收窄到混凝土肋附近，能保留孔形和杂草、水洼的分布。离线默认参数在这次测试里破坏了孔壁，即使审计仍为 PASS。
- 可以把孔距和对边相位检查加入周期材质的验收。两类结构化案例都出现了数值判定漏报几何缺陷。

## 复现

从 Skill 目录运行下列命令。原始生图、改图和针对本样品的网格校正脚本已保留。参数采用 [实际提示词](prompts.md)。

```powershell
$caseDir = 'examples/parking-grass-pavers'
$caseOut = 'parking-recheck'
py -3.11 "$caseDir/align_grid.py"
py -3.11 scripts/ortho_tile_pipeline.py prepare-cross --in "$caseDir/aligned/tile.png" --out-rolled "$caseOut/rolled_cross.png" --band-ratio 0.075
py -3.11 scripts/ortho_tile_pipeline.py fuse-cross --rolled "$caseOut/rolled_cross.png" --healed "$caseDir/healed_cross.png" --compare-raw "$caseDir/aligned/tile.png" --out "$caseOut/mode_a/tile.png" --proof "$caseOut/mode_a/proof_sheet.jpg" --report "$caseOut/mode_a/audit_report.json" --band-ratio 0.04 --core-ratio 0.016
py -3.11 scripts/ortho_tile_pipeline.py heal-offline --in "$caseDir/aligned/tile.png" --out "$caseOut/mode_b/tile.png" --proof "$caseOut/mode_b/proof_sheet.jpg" --report "$caseOut/mode_b/audit_report.json"
py -3.11 scripts/ortho_tile_pipeline.py audit --in "$caseOut/mode_a/tile.png"
```
