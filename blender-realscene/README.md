# Blender RealScene (`blender-realscene`)

> **拒绝“单镜头贴图假景”与“盲写脚本不看图” —— 从真实地点与参考照片出发，集五点机位反求、米制程序化街景建模、物理风化遮罩与多视角 Cycles 渲染复查于一体的 Blender 实景重建工坊。**  
> *An Agent Skill for photo-matched real-world location reconstruction, procedural architectural modeling, and closed-loop multi-angle Cycles look development in Blender.*

---

## 为什么需要这款 Skill？

直接让通用 AI 助手“照着这张照片在 Blender 里还原街道/建筑”，往往会陷入四类典型失效模式：

1. **单视角拉扯假景（Single-Frame Matte Fake）**：为了凑单张参考图的透视，强行拉伸街道宽度或把照片直接贴在平板上，镜头稍微推近或转到街角就彻底穿帮。
2. **盲写 `bpy` 脚本不看成图**：脚本运行零报错不代表画面成立——门槛悬空、共面闪烁、法线亮斑、窗玻璃像发光板、微缩玩具感等问题必须通过实际渲染读图才能发现。
3. **随机种子耦合，改一扇窗乱整条街**：直接用全局随机数或跨进程不稳定的 `hash()` 生成构件变化，局部微调一栋楼时整条街的砖石和门窗全部洗牌。
4. **试拍条件漂移，把“最后一版”误当“最佳版”**：每轮修改顺手改动机位、曝光或采样，缺乏锁定基准的前后对照，退步了也无法回滚。

`blender-realscene` 将经过复杂历史街区实战检验的 **公开地理考据 + 五点水平针孔机位拟合 + 稳定哈希程序化规则 + 米制立面雨水风化生成 + 多机位（`A 主视角 / B 转角近景 / C 反向回望`）锁定条件试拍登记管线** 封装为标准化 AI Skill，驱动 Agent 自主看图迭代直至空间真正成立。

---

## 目录结构

```text
blender-realscene/
├── SKILL.md                              # AI 核心工作流规范（考据建证、视线还原、样段扩展、视觉迭代闭环与交付标准）
├── README.md                             # 开源安装、适用情景与工具链说明
├── agents/
│   └── openai.yaml                       # Codex / OpenAI Agent 界面展示元数据与默认唤醒提示词
├── scripts/
│   ├── fit_view.py                       # 基于 NumPy 阻尼最小二乘的五点水平透视机位、焦距与竖向移轴拟合器
│   ├── proof.py                          # Blender 后台无损试拍器（支持 check 投影核对、clay 灰模排障、beauty 成片校样）
│   ├── review.py                         # 拍摄条件漂移校验与多轮视觉复查记录器（强制登记 keep / reject / partial）
│   └── runoff.py                         # 纯程序化米制立面风化通道生成器（窗台下积灰、雨水垂向漫流与墙根返潮、管道锈迹）
└── references/
    ├── craft.md                          # 测绘建模法则、跨进程稳定随机源、风化/湿路面/天光排障指南与爱丁堡案例索引
    ├── operations.md                     # 机位标定 JSON 规范、PowerShell/Bash 后台试拍与复查命令手册
    ├── edinburgh-prompt.md               # w1379 爱丁堡老城实景重建原始创作提示词参考
    └── edinburgh-LICENSE.txt             # 方法来源参考项目的 MIT 许可证文本
```

---

## 环境依赖与快速安装

### 环境要求
- **Blender**：推荐 **Blender 4.1+ / 5.x**（兼容 3.6+ 后台 Cycles 渲染）
- **Python 3 + `numpy`**：供外部运行 `fit_view.py` 与 `review.py`（`proof.py` 与 `runoff.material_image()` 直接运行在 Blender 内置 Python 环境中）

```bash
pip install numpy
```

### 安装 Skill
将 `blender-realscene` 文件夹复制到对应目录即可被主流 AI 助手（Antigravity、Claude Code、Codex、Cursor、Windsurf 等）自动发现：

- **全局安装（推荐，本机所有项目通用）**：
  ```bash
  # macOS / Linux
  cp -r blender-realscene ~/.agents/skills/blender-realscene
  ```
  ```powershell
  # Windows PowerShell
  Copy-Item -Recurse -Force .\blender-realscene "$HOME\.agents\skills\blender-realscene"
  ```
- **项目级安装（随团队 Git 仓库共享）**：放置于目标仓库的 `.agents/skills/blender-realscene/`。

---

## 如何使用

### 1. 在 AI 对话中直接唤醒

提供真实地点名称与一张或多张参考照片，在对话中输入：
> *“使用 `blender-realscene` 重建【重庆山城巷 / 爱丁堡 Waverley Bridge】，参考照片见附件。请先测绘校准机位与白模视线，建立 A/B/C 多机位持续试拍看图迭代，交付可重建脚本与 `.blend` 工程。”*

AI 会自动执行以下闭环流程：
1. **建立地理与尺度证据**：核查地图轮廓、高程坡度、街景与当地建筑材料年代规律，区分实测值、推断值与创作补足，并维护 `progress.md`。
2. **还原机位与米制白模**：提取至少 5 个前后分散的地标锚点拟合水平机位，搭建地形、地块与屋脊白模，量化重投影像素误差（`du, dv`）。
3. **样段验证与程序化扩展**：设立 `A（主视角）/ B（近景转角）/ C（反向回望）` 摄影机，先跑通代表性窗洞/转角/路缘样段，再用对象级稳定哈希种子与 `runoff.py` 风化遮罩扩展全街区。
4. **锁定条件试拍与看图复查**：每轮后台渲染 PNG 并实际读图比对，使用 `review.py` 锁定曝光与机位条件，保留有效改进、回滚退步假设。

### 2. 独立使用四件套测绘与试拍工具

#### ① 五点地标机位与移轴拟合（`fit_view.py`）
准备好包含画幅尺寸、初始猜测（`[x, y, 朝向度数, 水平视角度数]`）、可选地平线像素纵坐标 `horizon_v` 及至少 5 个地标米制坐标与图像横坐标 `u` 的 `anchors.json`：

```bash
python -X utf8 blender-realscene/scripts/fit_view.py anchors.json
```
输出 36 mm 水平传感器适配（`sensor_fit = "HORIZONTAL"`）下的米制站位 `xy_m`、方位角 `bearing_deg`、焦距 `lens_mm`、竖向移轴 `shift_y` 与各锚点重投影残差。

#### ② 后台无损多机位校样与重投影核查（`proof.py`）
在独立后台进程中打开已保存的 `.blend` 工程，支持 `check`（仅核对相机状态与锚点投影误差）、`clay`（关闭合成的灰模排障）与 `beauty`（保留调色的 Cycles 成片校样），绝不覆写原工程：

```powershell
# Windows PowerShell
$run = @('-b','--factory-startup','--disable-autoexec','D:\Scene\street.blend','--python-exit-code','5','-P','blender-realscene/scripts/proof.py','--')
& "blender.exe" @run --scene Street --cameras A B C --mode check --anchors anchors.json --out checks/camera01
& "blender.exe" @run --scene Street --cameras A B C --mode clay --width 640 --samples 6 --out proofs/001
& "blender.exe" @run --scene Street --cameras A B C --width 800 --samples 12 --out proofs/002
```

#### ③ 拍摄条件锁定校验与视觉复查登记（`review.py`）
对比前后两轮 `proof.json` 是否存在未声明的机位/曝光/采样漂移，并在人工或 Agent 读图后写入不可篡改的 `review.json`：

```bash
python -X utf8 blender-realscene/scripts/review.py proofs/002 --previous proofs/001 \
  --decision keep \
  --seen "B 视角右下门槛悬空" \
  --change "按斜坡高程独立计算门槛落点" \
  --result "接地阴影连续，A 与 C 无退步" \
  --next "细化左侧雨后路面水洼粗糙度过渡"

# 汇总查看整个试拍目录的演进历史
python -X utf8 blender-realscene/scripts/review.py proofs
```

#### ④ 米制立面雨水风化与锈迹遮罩（`runoff.py`）
在 Blender 构建脚本中直接按墙面真实米制宽高、窗台位置 `(左, 右, 距地高)` 与金属管道横坐标生成打包的 `Non-Color` 浮点贴图（`R`：窗台下避雨积灰，`G`：雨水漫流与墙脚返潮，`B`：管道节段锈迹）：

```python
from runoff import material_image

mask = material_image(
    "Wall exposure", width=6.0, height=6.0,
    sills=[(1.0, 2.2, 1.2), (3.6, 4.9, 4.2)],
    pipes=[5.4], seed=37, ppm=48,
)
```

---

## 适用情景与边界

- **适用情景**：
  - **照片级真实地点 3D 重建**：根据实拍图和地点信息还原可多角度环绕浏览的真实街区、历史建筑、桥梁或庭院。
  - **游戏关卡与影视预演实景底座**：快速构建尺度准确、转角不穿帮、具备程序化局部可编辑能力的写实 Blender 场景。
  - **既有 Blender 实景工程续做与 Cycles 质感排障**：接手半成品工程，通过灰模/成片锁定对比修复透视偏差、微缩玩具感、接缝闪烁或材质脏斑。
  - **实景多镜头漫游短片**（按需扩展）：在静帧空间验证成立后，进一步编排运镜路径、对焦插值与地标对齐转场。
- **不适用情景**：
  - 仅需识别照片拍摄地点的纯地理定位请求（无需三维建模）。
  - 单张 2D 修图、照片滤镜或 AI 平面概念画生成。
  - 无真实世界空间参照的纯奇幻概念造型、单体道具/角色雕刻，或与实景重建无关的常规软件排错。

---

## 方法来源与许可

本技能的方法论归纳自 w1379 的开源实景工程 [Edinburgh Through the Lens](https://github.com/w1379/Edinburgh-Through-the-Lens/tree/1bc5166)，随附原始提示词与参考项目代码文档遵循 [MIT 许可](references/edinburgh-LICENSE.txt)；`scripts/` 下的可执行工具均为面向通用新地点的独立编写实现，无需安装原仓库即可离线运行。
