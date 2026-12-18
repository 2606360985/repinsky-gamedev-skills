# 现场操作

下列命令默认以 PowerShell 表示（试拍附 Bash 对照）。用本次实际加载的 SKILL.md 所在目录设置 $skill，使用独立工作目录作为当前目录。用 python -V 和 blender --version 确认环境（推荐 Blender 4.1+ / 5.x，兼容 3.6+ 后台 Cycles；多版本共存时优先选用较新稳定版）。依次找 BLENDER 环境变量、PATH、注册安装位置或现有构建日志指定的程序。Windows 的 Steam 版可按盘符检查 Program Files (x86)/Steam/steamapps/common/Blender/blender.exe 和其他游戏库。只在当前命令中指定路径。普通 Python 运行 fit_view 和 review，Blender 的 Python 运行 proof。中文管道输出使用 python -X utf8，必要时将当次 PowerShell 的 [Console]::OutputEncoding 设为 [Text.Encoding]::UTF8。

## 机位

从同一裁切画幅记录像素。方形像素、左上原点，u 向右，v 向下。挑至少五个前后分散且在地图上可辨的锚点。用当地投影坐标转为局部米制，约定 X 右、Y 前、Z 上。朝向从 +Y 向 +X 顺时针量，若 +Y 为北即真方位近似。地形、建筑和相机统一原点。下面是合成示例，实际需换成目标数据。

```json
{
  "size":[1200,800],
  "start":[1,-2,1,56],
  "radius_m":20,
  "horizon_v":460,
  "points":[
    {"label":"近端","x":-4,"y":10,"u":120},
    {"label":"远端","x":-4,"y":18,"u":333.33},
    {"label":"山墙","x":-1,"y":40,"u":570},
    {"label":"转角","x":6,"y":25,"u":888},
    {"label":"塔尖","x":18,"y":90,"u":840}
  ]
}
```

```powershell
python -X utf8 "$skill/scripts/fit_view.py" anchors.json
```

- start 依次为猜测的 X、Y、朝向度数、水平视角度数。radius_m 限定各轴搜索半宽。需要 NumPy，可用项目现有 Python 虚拟环境。拟合器只解水平针孔、居中主点、相机水平且无滚转的场景。强畸变、全景或仰拍应改用适合的标定方法，缺点位时直接用白模手动投影核对。
- 校对多个初值、另一视角与真实道路位置，尽量预留独立锚点。小残差不能证明真实站位。查看误差最大的点是标注错、屋檐出挑还是误认了楼角。先按来源可信度设容差，例如粗模可从画宽的 2% 开始，清晰锚点继续细化。
- 输出为水平适配、36 mm 宽感光面。在 Blender 脚本中写入相机参数时，必须显式设置 `cam.data.sensor_fit = "HORIZONTAL"` 与 `cam.data.sensor_width = 36`（Blender 默认的 `AUTO` 在高大于宽的竖幅照片下会自动切换为竖向适配，导致焦距和移轴出现 `画高/画宽` 倍偏差）。镜头沿 (sin θ, cos θ, 0) 看，Blender 中用方向向量的 to_track_quat('-Z','Y')。地面高度加眼高决定相机 Z。可选 horizon_v 推出竖向移轴。换竖向适配时，若传感器高也是 36 mm，焦距和移轴均乘画宽/画高，保持画面不变。不要把拟合的数值当作原相机 EXIF。
- 添加真实 z 和 v 可检查垂直误差。倾斜时每个点需 z。proof 以实际工程的镜头重新投影，du、dv 是投影减目标的像素误差，只对第一台相机生效。投影无法验证物体是否真的建在此处或是否被遮挡。校核时禁用额外后期裁切及镜头畸变。

## 试拍

先用小场景验证后台渲染、PNG 读回和可用设备。$blender 设为可执行文件完整路径，$project 为绝对 .blend 路径。每轮使用新目录。参数传给脚本要放在双连字符之后。

```powershell
# Windows PowerShell
$run = @('-b','--factory-startup','--disable-autoexec',$project,'--python-exit-code','5','-P',"$skill/scripts/proof.py",'--')
& $blender @run --scene Street --cameras A B C --mode check --anchors anchors.json --out checks/camera01
& $blender @run --scene Street --cameras A B C --mode clay --width 640 --samples 6 --out proofs/001
& $blender @run --scene Street --cameras A B C --width 800 --samples 12 --out proofs/002
```

```bash
# macOS / Linux Bash
run=(-b --factory-startup --disable-autoexec "$project" --python-exit-code 5 -P "$skill/scripts/proof.py" --)
"$blender" "${run[@]}" --scene Street --cameras A B C --mode check --anchors anchors.json --out checks/camera01
"$blender" "${run[@]}" --scene Street --cameras A B C --mode clay --width 640 --samples 6 --out proofs/001
"$blender" "${run[@]}" --scene Street --cameras A B C --width 800 --samples 12 --out proofs/002
```

只使用自己的工程或可信项目。场景名可用唯一前缀，摄影机名必须准确。省略两项会使用打开工程的活动场景与机位。多画幅工程分场景执行以保留各自尺寸和曝光。指定 --frame 可检查运镜。默认自动探测可用后端；若 NVIDIA 驱动较旧触发 `OptiX initialization failed` 警告或异常，可显式指定 `--device CUDA`；`--device CPU` 可完全避开不兼容的 GPU。退出码非零时检查输出目录，解决再换目录复拍。

- check 只记录，clay 使用灰色材质覆盖且关闭合成，透明窗和自发光也会改变。beauty 使用工程材质与现有合成，临时禁用序列编辑器、额外文件输出、立体与渲染边界。多场景合成、专用插件、联动相机标记或自定义通道优先用项目渲染器。记录的 width 对应按原分辨率取整百分比，最大 100%。输出为 8 位 PNG 校样，不覆写 .blend。正式出图恢复目标设置。
- 大工程先检查可用内存、显存、磁盘。降低采样只减少光追工作量。几何加载压力应从分区、重复网格、纹理尺寸、细分和 BVH 入手。先在副本中简化，必要时分进程、分机位。遇到资源耗尽停止自己的试拍进程，避免无变化重试。
- 实际用图像查看工具打开每个 PNG。校验锁定条件并填写观察记录。下面文字只是格式示例，按实际图像改写。第一轮省略 --previous。不可将 reject 当作后续基准。

```powershell
python -X utf8 "$skill/scripts/review.py" proofs/003 --previous proofs/002
python -X utf8 "$skill/scripts/review.py" proofs/003 --previous proofs/002 --decision keep --seen "B 右下的门槛悬空" --change "按路面重算下缘" --result "接地阴影连续，A 和 C 无退步" --next "复查左侧玻璃"
python -X utf8 "$skill/scripts/review.py" proofs
```

决策值为 keep、reject 或 partial。有意调整了机位、曝光、采样等须用 --drift 说明，否则工具拒绝登记有差异的对照。它比较 proof.json 中的拍摄条件，不评图，也不检测所有可能的场景变化。每次输出只登记一次。续做时先复核 progress.md 和证据图，按补零的目录名排序。若改为新工程版本，请同步更新 $project 并重新定义 $run。
