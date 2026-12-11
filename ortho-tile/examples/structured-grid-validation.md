# 规则材质几何回归验证

使用两次实测留存的 PNG。两组都是 1024×1024，横纵各 8 个周期，标称间距 128 px，裁切相位为 0.5。光度列使用原有的像素接缝、亮度与锐度指标。

| 样品 | 光度 | 几何 | 总判定 | 观察 |
|---|---|---|---|---|
| 人行道方砖 Mode A 成品 | PASS | PASS | PASS | 8×8，跨边界缝距 127.5 / 128.5 px，砖缝连续 |
| 人行道方砖六槽直出 | PASS | PASS | PASS | 8×8，底图已对齐 |
| 人行道方砖离线修复 | PASS | FAIL | FAIL | 砖缝间距和相位错位，多个局部断点 |
| 人行道方砖简短提示词对照 | FAIL | FAIL | FAIL | 预期 8×8，检测到 6×6 |
| 停车植草砖 Mode A 成品 | PASS | PASS | PASS | 8×8，跨边界孔距 129 / 129 px，孔壁连续 |
| 停车植草砖原图 | PASS | FAIL | FAIL | 跨边界孔距 164 / 153 px，边带偏宽 |
| 停车植草砖网格校正后 | FAIL | PASS | FAIL | 格距与相位通过，混凝土接缝仍需修复 |
| 停车植草砖离线修复 | PASS | FAIL | FAIL | 局部孔壁断开或错位 |

[人行道成品几何报告](sidewalk-concrete/mode_a/grid_audit.json) · [停车植草砖成品几何报告](parking-grass-pavers/mode_a/grid_audit.json)

已测试 `prepare-cross` 的原图预检、`fuse-cross` 的成品通过路径，以及 `heal-offline` 写出诊断后以退出码 1 拒绝错位候选。修缝后的报告与对同一个保存文件运行独立 `audit` 一致。秋叶草地示例沿原入口复核仍为 PASS。

从 Skill 目录重新运行成品和有代表性的失败样品：

```bash
python scripts/ortho_tile_pipeline.py audit --in examples/sidewalk-concrete/mode_a/tile.png --grid joints --grid-size 8 8
python scripts/ortho_tile_pipeline.py audit --in examples/sidewalk-concrete/mode_b/tile.png --grid joints --grid-size 8 8
python scripts/ortho_tile_pipeline.py audit --in examples/parking-grass-pavers/mode_a/tile.png --grid openings --grid-size 8 8
python scripts/ortho_tile_pipeline.py audit --in examples/parking-grass-pavers/direct/tile.png --grid openings --grid-size 8 8
python scripts/ortho_tile_pipeline.py audit --in examples/parking-grass-pavers/mode_b/tile.png --grid openings --grid-size 8 8
python -m unittest discover -s tests -v
```
