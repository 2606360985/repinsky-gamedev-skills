# Ortho-Tile 人行道地砖实测

**样品规格**：暖灰色预制混凝土方砖，正交俯视、无明显方向光，覆盖约 2 m × 2 m。横纵各 8 个周期，每块砖约 25 cm。内置 ImageGen 两次生图均返回 1254 × 1254，测试成品统一由本 Skill 的图像加载流程缩放为 1024 × 1024。交付选用 [模式 A 色彩图](mode_a/tile.png)。

## 提示词对照

简短提示词与六槽提示词均指定了正视俯拍、8×8 网格和材质。简短提示词这一轮得到 6×6 网格，砖缝沿着画布外沿。六槽版本额外指定了砖缝在每轴的位置、外边从半砖处裁切、均匀光照及微小颗粒的尺度。这一轮得到了预期的 8×8 周期，外边两侧的半块砖在平铺时能接成一块，原图已通过数值和目视检查。每条生图提示词只有一次样本，结果无法估计稳定命中率或拆分各槽位的贡献。

[完整提示词](prompts.md) · [简短对照的平铺图](control/proof_sheet.jpg) · [六槽直出的平铺图](direct/proof_sheet.jpg)

## 同一底图的管线对照

| 样品 | 接缝跳跃比 X / Y | 最大边缘亮度差 | 暗角差 | 接缝锐度比 | 脚本审计 | 2×2 与 3×3 目视 |
|---|---:|---:|---:|---:|---|---|
| 简短提示词直出 | 1.6380 / 1.7691 | 1.012 | 1.378 | 1.1120 | FAIL | 6×6，画布外沿是砖缝 |
| 六槽直出 | 0.9916 / 0.9371 | 0.725 | 0.543 | 0.9501 | PASS | 8×8，砖缝连续，保留原始表面细节 |
| 模式 A，AI 十字修复 + 融合 | 0.9009 / 0.8056 | 0.073 | 0.061 | 0.9175 | PASS | 网格连续，未见明显拼接十字或明暗方块 |
| 模式 B，离线拼接 | 0.9515 / 1.0287 | 0.644 | 0.572 | 1.0228 | PASS | 多处砖缝终止、错位和变成双线，目视淘汰 |

数值来自各目录的 `audit_report.json`。模式 A 的外围相关系数是 **0.7137**，通过 Skill 的 0.70 门槛。重新从导出的 8-bit PNG 审计，模式 A 的 X/Y 为 0.9003/0.8054，模式 B 为 0.9513/1.0289，判定一致。模式 A 比直出版本改善了边缘跳跃比和宏观亮度指标，锐度比略降。直出版本也适合本次用途，可省去改图。

[模式 A 质检拼图](mode_a/proof_sheet.jpg) · [模式 A 交互平铺](mode_a/tile_inspector.html) · [模式 B 质检拼图](mode_b/proof_sheet.jpg)

## 对 Skill 的评估

1. **保留六槽模板，为周期材质补一个带边界相位的示例。** 给模型周期数、方向、缝宽和裁切位置。案例明确写出了每个周期的砖缝中心坐标，复用时可以按砖数计算。
2. **先审计底图，再决定是否修缝。** 底图通过现有指标与平铺目检后可以直接出图。底图有几何缺陷时优先测试保留砖缝的模式 A，并与底图并排看，确认改善。
3. **为结构化材质单独验收砖缝拓扑。** 模式 B 的误差搜索和审计都缺少对砖缝连通性的约束。当前接缝跳跃比是整条边的像素平均，锐度比也是区域平均，能漏过局部断线和内部错位。在方砖上建议追踪窄缝中心线，检查周期数、对边相位与每条缝的连续性。离线补块可先约束到整砖周期内取样，再比较表面误差。
4. **区分脚本运行成功和贴图验收通过。** 本次简短对照的审计报告为 `FAIL`，实测进程仍退出 `0`。批处理应读取 JSON 的 `final.verdict`，并对模式 A 检查 `anchor_correlation`。脚本可以提供严格退出模式，并在保存 PNG 后重新读取成品生成报告。

## 复现

从 Skill 目录运行。测试使用 Python 3.11、Pillow 10.4.0、NumPy 1.26.4。输入图和 AI 编辑图已留存，可重跑后处理。下方命令输出到工作目录下单独的复测文件夹。

```powershell
$caseDir = 'examples/sidewalk-concrete'
$caseOut = 'sidewalk-recheck'
py -3.11 scripts/ortho_tile_pipeline.py prepare-cross --in "$caseDir/raw_base.png" --size 1024 --out-rolled "$caseOut/rolled_cross.png"
py -3.11 scripts/ortho_tile_pipeline.py fuse-cross --rolled "$caseOut/rolled_cross.png" --healed "$caseDir/healed_cross.png" --compare-raw "$caseDir/raw_base.png" --out "$caseOut/mode_a/tile.png" --proof "$caseOut/mode_a/proof_sheet.jpg" --report "$caseOut/mode_a/audit_report.json"
py -3.11 scripts/ortho_tile_pipeline.py heal-offline --in "$caseDir/raw_base.png" --size 1024 --out "$caseOut/mode_b/tile.png" --proof "$caseOut/mode_b/proof_sheet.jpg" --report "$caseOut/mode_b/audit_report.json"
py -3.11 scripts/ortho_tile_pipeline.py audit --in "$caseDir/control/tile.png"
```
