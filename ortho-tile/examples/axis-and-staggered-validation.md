# 错缝铺与两方连续回归

使用之前生成的古建灰陶瓦、人行道方砖、停车植草砖复测。全部检查和修复在本地运行。单轴 AI 融合的 CLI 测试用同一张图的离线修复结果作为编辑输入，验证移缝、融合和像素锁定，不需要再次生图。

## 古建瓦与单轴修复

| 样品 | 模式 | 结果 |
|---|---|---|
| 古建瓦成品 | XY、4×6 错缝 | PASS，行序 `ABABAB`，相邻行偏移 127–128 px，尾 B 到首 A 偏移 126.5 px，标称 128 px |
| 原 Mode A 候选 | XY、4×6 错缝 | 光度 PASS，总判定 FAIL，第 1、3、5 行砖缝不连续 |
| 原 Mode B 候选 | XY、4×6 错缝 | FAIL，水平搭接数目和间距异常 |
| 成品横向裁条 1024×842 | X、4×5 错缝 | PASS，行序 `ABABA`，X/Y 接缝比 0.4275 / 8.4766 |
| 同一成品横向裁条 | XY、4×5 错缝 | FAIL，纵向缝不合格，首尾均为 A |
| 从未修复底图裁出的横条 | X、离线修复 | X 由 1.6178 降至 0.4276，Y 仍约 6.92，保存后独立重审 PASS |
| 未修复底图 | Y、离线修复 | Y 由 3.1451 降至 0.2186，X 仍约 1.60，保存后独立重审 PASS |

X/Y 离线修复均保留原宽高，目标边带之外的 PNG 像素逐个相同。单轴规格贯穿 `prepare-cross`、`fuse-cross`、`heal-offline`、`audit`。X-only 证明图目视确认只沿横向排成 1×3。通用的 AI 融合能力仍取决于编辑图是否保留几何。

[古建瓦逐行审计](ancient-staggered-roof/staggered_audit.json) · [单轴测量记录](ancient-staggered-roof/single_axis_validation.json) · [X-only 证明图](ancient-staggered-roof/x_only_proof.jpg)

## 之前两张地砖

用原来的 `--grid joints --grid-size 8 8` 和 `--grid openings --grid-size 8 8` 重跑。人行道方砖与停车植草砖两张成品的完整 JSON 和之前逐字段一致，仍为 PASS。两张离线错位候选仍为 FAIL 且退出 1。两组各自重新走完 Mode A 和 Mode B，四份输出 PNG 的 SHA‑256 与原文件一致。15 项单元与几何回归测试通过。

[人行道原报告](sidewalk-concrete/mode_a/grid_audit.json) · [停车植草砖原报告](parking-grass-pavers/mode_a/grid_audit.json)

## 试用与上下文开销

- **启动流程。** 在 Skill 入口选轴和拓扑，沿用同一套参数跑底图和成品。入口保留一个可复制命令。需要生图时读相应配方，失败后按几何与光度报告定位。底图直接通过时可省去修缝和额外的 AI 编辑。
- **首次读取。** 同一份入口文档按 UTF‑8、LF 归一化测量，从 13,009 降到 3,844 字节，缩短约 70%。案例、阈值和命令细节按需读取。
- **诊断输出。** 古建瓦 PASS 的完整 stdout 为 2,507 字节，`--summary` 为 85 字节，缩短约 97%。两张地砖从 1,952 / 1,960 字节各降为 86 字节。测量命令未附报告路径。详细坐标仍可通过 `--report` 保存到文件。
- **成本范围。** 字节是工具输出和文档体积的代理指标，实际 token 会受分词器和传入上下文的工具输出影响。新增几何检查和单轴离线修复使用 NumPy/Pillow，执行本身无需模型调用。
- **适用边界。** 逐行检测范围为水平半瓦错缝和可辨认的暗接缝。低对比、斜铺、多种交替偏移或不同的屋面结构需要目视复核。单轴校正适合布局已对齐的色差接边，几何失配仍要先校正。

## 复现命令

从 Skill 目录运行。单轴控制样例可用 Pillow 把成品裁到 842 px 高。下例中的审计报告是输出文件。

```powershell
$roof = 'examples/ancient-staggered-roof'
python scripts/ortho_tile_pipeline.py audit --in "$roof/ancient_gray_roof_tile.png" --grid staggered --grid-size 4 6 --grid-phase 0 0 --report roof_audit.json --summary
python -c "from PIL import Image; Image.open('$roof/direct/tile.png').crop((0,0,1024,842)).save('roof_strip.png')"
python scripts/ortho_tile_pipeline.py heal-offline --in roof_strip.png --out roof_strip_fixed.png --axis x --grid staggered --grid-size 4 5 --grid-phase 0 0 --proof roof_strip_proof.jpg --report roof_strip_audit.json --summary
python scripts/ortho_tile_pipeline.py heal-offline --in "$roof/direct/tile.png" --out roof_y_fixed.png --axis y --grid staggered --grid-size 4 6 --grid-phase 0 0 --summary
python -m unittest discover -s tests -v
```
