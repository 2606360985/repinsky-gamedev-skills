# Ortho-Tile (`ortho-tile`)

> **告别 AI“伪四方”拼缝、明暗棋盘格与糊十字 —— 一套集防伪提示词框架、双模式环面闭合管线与数学级质检于一体的游戏真四方连续贴图工坊。**  
> *An Agent Skill for generating, toroidally healing, and mathematically verifying true four-way seamless (`四方连续`) game textures.*

---

## 为什么 AI 直出的“无缝贴图”几乎都是“伪四方”？

主流生图模型是在**有界欧几里得矩形**上作画，而非**二维环面（Torus $T^2$）**。直接向模型索要 `"seamless tileable texture"`，通常会同时踩中五类典型伪四方陷阱：

1. **几何断层（Edge Step）**：树叶、石块、砖缝在画布边界被生硬腰斩，左右/上下无法对齐。
2. **明暗棋盘格（Illumination Checkerboard）**：画面自带斜向光照梯度或暗角（Vignette），平铺成 `3x3` 后立刻出现一格亮一格暗的棋盘网格。
3. **糊十字幽灵重影（Blurry Feather Cross）**：用 PS 传统羽化/渐变蒙版硬融合错位边缘，导致贴图正中出现一条发虚发糊的重影十字。
4. **俯仰透视漂移（Perspective Horizon Band）**：相机不是严格 90° 垂直俯拍，导致上半部分物体比下半部分小，平铺后出现周期性水平断带。
5. **显眼“主角”波点重复（Hero Polka-Dot）**：画面里出现一簇格外显眼的亮黄花丛或大树枝，平铺后满屏规律性重复。

`ortho-tile` 用六槽提示词、按轴修复和数值与目视质检配合处理这些问题。先审底图，再按实际缺陷选择修复方法。

---

## 目录结构

```text
ortho-tile/
├── SKILL.md                                # AI 核心主规范（五大铁律、双模式工作流、硬性验收门槛）
├── README.md                               # 中文使用说明与开源指南
├── scripts/
│   ├── ortho_tile_pipeline.py              # CLI 自动化管线（poly2 去渐变、半周期错位、DP 最小误差切割、拉普拉斯融合与数学质检）
│   ├── grid_audit.py                       # 规则网格的孔距、边界相位、砖缝和孔壁连续性检查
│   └── tile_inspector.html                 # 零依赖单文件网页无限平铺质检器（缩放/拖拽、十字接缝线、对比卷帘、亮度体检与边缘跳跃实时测算）
├── references/
│   ├── prompt-framework.md                 # 6 槽位反伪四方提示词配方、5 大画风预设、6 类材质模板与跨模型适配表
│   └── seam-math-and-qa.md                 # 伪四方诊断表、环面边界闭合（Segment A/B）数学原理与引擎导入建议
└── examples/
    └── autumn-leaf-grass/                  # 实测案例：风格化手绘秋叶草地真四方贴图、质检拼图与数学审计报告
```

---

## 快速安装

将 `ortho-tile` 文件夹复制到目标 Agent 的技能目录即可自动发现：

- **全局安装（推荐，所有游戏项目通用）**：
  ```bash
  # macOS / Linux
  cp -r ortho-tile ~/.agents/skills/ortho-tile
  ```
  ```powershell
  # Windows PowerShell
  Copy-Item -Recurse -Force .\ortho-tile "$HOME\.agents\skills\ortho-tile"
  ```
- **项目级安装**：放置于目标仓库的 `.agents/skills/ortho-tile/`。

---

## 如何使用

### 1. 在 AI 对话中直接调用
对编程/美术助手说：
> *“使用 `ortho-tile` 为我的游戏生成一张真四方连续的[材质与画风]，先对齐规格，再用双模式管线闭合接缝并输出 `proof_sheet.jpg` 与数学审计报告。”*

### 2. 单独运行 Python 闭环管线

环境仅需 Python 3 + `Pillow` + `numpy`：

```bash
pip install pillow numpy
```

#### 模式 A（推荐）：AI 跨中心十字缝重绘 + Python 外边缘锁死闭环
1. **去渐变 + 半周期错位**：将四边真实接缝搬运到画面中心 `+` 字位置：
   ```bash
   python ortho-tile/scripts/ortho_tile_pipeline.py prepare-cross \
     --in raw_base.png \
     --size 1024 \
     --out-rolled work/rolled_cross.png \
     --out-mask work/cross_mask.png \
     --out-guide work/rolled_guide.jpg
   ```
2. **AI 局部重绘**：用 [references/prompt-framework.md](./references/prompt-framework.md) 中的 **Center-Cross Heal Prompt** 让生图模型仅修复 `rolled_cross.png` 正中心的 `+` 字接缝，产出 `healed_cross.png`。
3. **外边缘锚定校色 + DP 最小误差切割 + 环面闭合 + 质检交付**：
   ```bash
   python ortho-tile/scripts/ortho_tile_pipeline.py fuse-cross \
     --rolled work/rolled_cross.png \
     --healed work/healed_cross.png \
     --compare-raw raw_base.png \
     --out out/final_tile.png \
     --proof out/proof_sheet.jpg \
     --report out/audit_report.json \
     --html out/tile_inspector_demo.html
   ```

#### 模式 B（零 API 离线兜底）：纯本地环形最小误差切割闭合
无需二次调用 AI 改图，直接由 Python 在本地利用内部干净纹理条带 + 环形动态规划最小误差切割 + 多频拉普拉斯融合闭合接缝：

```bash
python ortho-tile/scripts/ortho_tile_pipeline.py heal-offline \
  --in raw_base.png \
  --size 1024 \
  --out out/final_tile.png \
  --proof out/proof_sheet.jpg \
  --report out/audit_report.json \
  --html out/tile_inspector_demo.html
```

### 3. 使用网页无限平铺质检器
双击打开 `scripts/tile_inspector.html`（或管线导出的 `tile_inspector_demo.html`），支持：
- 直接拖入任意 PNG/JPG 贴图，无限画布平移与 `0.25x–4.0x` 无级缩放；
- 一键切换**十字接缝辅助线**与 **`2x2` 四角交汇准星**；
- **对比卷帘**（对比修补前后）与**明暗/棋盘格体检滤镜**；
- 浏览器拖入的贴图即时显示边缘检查。由 CLI 导出的质检器也显示该次几何审计结果。

### 4. 验收规则材质

同一组网格参数用于底图预检、修缝和成品审计。方砖直缝用 `--grid joints`，植草砖等规则暗孔用 `--grid openings`，横向半瓦错缝用 `--grid staggered`。默认相位为半个周期。古建瓦样品的首行 A 竖缝和水平搭接都落在画布边缘，因此使用 `--grid staggered --grid-size 4 6 --grid-phase 0 0`。

```bash
python scripts/ortho_tile_pipeline.py audit --in final_tile.png \
  --grid openings --grid-size 8 8 --grid-phase 0.5 0.5 \
  --report audit_report.json --proof proof_sheet.jpg
```

报告里的 `geometry` 给出周期数、间隔、裁切相位和局部断点，错缝铺还给出逐行相位、相邻行偏移及首尾衔接。几何 FAIL 会覆盖光度 PASS。启用 `--grid` 或单轴选择后，`audit`、`fuse-cross` 和 `heal-offline` 对 WARN 或 FAIL 退出 1，`prepare-cross` 只按底图几何结果退出。加 `--summary` 可缩短标准输出，`--report` 仍写入完整 JSON。

### 5. 两方连续

四条命令都支持 `--axis x`（左右重复）或 `--axis y`（上下重复）。默认 `xy` 保留原流程。单轴修复保留原图宽高，显式传入 `--size` 时按最长边等比缩放。

```bash
python scripts/ortho_tile_pipeline.py heal-offline --in strip.png --out strip_fixed.png --axis x --edge-band 8 --summary
python scripts/ortho_tile_pipeline.py audit --in strip_fixed.png --axis x --proof strip_proof.jpg --report strip_audit.json --summary
```

离线单轴在指定边带修正像素差，适合几何已经对齐的底图。AI 修缝可使用 `prepare-cross` 和 `fuse-cross` 的同一个 `--axis`，仅修复移到中线的接边。单轴证明图分别显示 1×3 或 3×1。X-only 错缝条带填入实际可见行数，允许奇数行。

[几何指标与阈值](references/seam-math-and-qa.md#structured-grid-geometry) · [古建瓦与单轴回归](examples/axis-and-staggered-validation.md) · [两种地砖回归](examples/structured-grid-validation.md)

---

## 实测验收案例：`examples/autumn-leaf-grass/`

项目内置了基于本 Skill 实际生成并经过数学与视觉双重验收的 **风格化手绘秋叶草地** 案例：
- [autumn_leaf_grass_tile.png](./examples/autumn-leaf-grass/autumn_leaf_grass_tile.png) — 最终 `1024×1024` 真四方连续贴图
- [proof_sheet.jpg](./examples/autumn-leaf-grass/proof_sheet.jpg) — 含修复前后 `2x2` 四角放大对比与 `3x3` 无缝平铺墙
- [audit_report.json](./examples/autumn-leaf-grass/audit_report.json) — 接缝跳跃比、明暗漂移、锐度保持率全指标 `PASS` 审计报告
- [tile_inspector_demo.html](./examples/autumn-leaf-grass/tile_inspector_demo.html) — 可直接双击在浏览器交互平铺检验的独立网页 Demo
