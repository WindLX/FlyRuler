# Phase A — Godot 4.7 实时三维可视化

## 目标

Phase A 使用纯 GDScript 消费进程内 `FlyRulerRuntime` GDExtension，提供稳定的实时多机渲染、Orbit/Cockpit/Free 相机、基础 HUD、飞机选择和高空观察环境。动力学、协议、store、playback 与 Web management 继续由外部仿真和 `fly_ruler_proto` 负责。

## 架构

项目按 feature 组织：

- `features/runtime`：native runtime 生命周期、snapshot 边界、严格类型数据与坐标转换。
- `features/aircraft`：preset Resource、动态 AircraftVisual、样本插值和多机生命周期。
- `features/camera`：一个 Camera3D/PhantomCameraHost 和三个互斥 PCam。
- `features/ui`：单 CanvasLayer、HUD、响应式飞机抽屉和空状态。
- `features/app_controller.gd`：只执行 signal-up/call-down 编排。

应用层不使用 C#、Mono SDK、全局业务 SignalBus 或每帧 native Dictionary 轮询。GDExtension 对象只允许在 `SnapshotAdapter` 中访问。

## 数据与坐标

- NED `(north,east,down)` 映射为 Godot `(east,-down,-north)`。
- FRD `(forward,right,down)` 映射为 Godot local `(right,-down,-forward)`。
- wire quaternion 经基变换映射到 Godot；零和非有限 quaternion 被拒绝为 identity 并由测试覆盖。
- AircraftVisual 根节点只应用协议 transform；ModelPivot 只应用模型 scale/axis 修正。
- 只有源 timestamp 改变才推进 previous/current 缓冲；revision 变化、stale 状态切换和重新生成立即重置，位置 Lerp、姿态最短弧 Slerp。

## 相机

- Orbit 使用 Phantom Camera Third Person，RMB 环绕、滚轮缩放，并按 preset 包围半径自动 framing。
- Cockpit PCam 的 pose 由 CameraController 从所选飞机 CockpitEye 唯一写入，叠加 RMB head-look；Space 回正。
- Free PCam 继承当前视点，WASD/QE 移动、RMB 观察、Shift 加速。
- `1/2/3` 切换相机；同一时刻只有一个 PCam priority 为 active。
- 没有显式 CockpitEye 的 preset 禁止进入 Cockpit，不以机体原点作为 fallback。
- runtime 无飞机时进入固定展厅 Free Camera，用户可自由浏览；首架 runtime 飞机出现时通过 Phantom Camera tween 自动过渡到该机 Orbit。

## 环境和 UI

主世界使用 ProceduralSky、AgX tonemap、DirectionalLight、大气雾和参考地景。runtime 无数据时显示固定展厅：Quad 位于棚区，737 与 F-16 位于跑道，eVTOL 位于带安全环、引导灯和中心标识的独立运行停机坪。这些原点只属于待机展示，runtime 飞机仍使用统一 NED 世界坐标，避免破坏多机相对位置。等待连接卡片收纳在左上安全区，HUD 与右侧飞机抽屉不遮挡画面中心。

## 验证

- `just check`：Godot 4.7 editor/headless 场景导入。
- `just test`：坐标、quaternion、preset、timestamp 去重、插值、revision/stale 重置与独立 AircraftVisual 场景测试。
- `examples/client_example.py --count 1|2|4 --hz 15|30|60|120 --hz-step N`：真实 UDP 多机与不同输入频率闭环；`--scenario stale|despawn --active-seconds N` 提供确定性生命周期 fixture。
- 每个视觉里程碑都运行真实 Vulkan Forward+ 窗口并检查截图；空场景、单机、多机、飞机切换和三种相机模式均不得出现 clipping、错误轴向或 UI 中心遮挡。

## 视觉验收记录

验收环境为 `/usr/bin/godot-mono` 的 Godot `4.7.stable.mono`、godot-rust API/runtime `4.7.stable.mono.arch_linux`、Vulkan Forward+ 和 NVIDIA GeForce RTX 5090。截图使用主项目资源、固定 1280×720 viewport、默认 62° FOV、0.25 m near plane；另对空状态执行了 1920×1080 与 2560×1440 响应式检查。

空状态确认天空、地平线、曝光、连接地址和中心引导清晰，飞机抽屉不遮挡画面中心：

![Phase A empty state](images/phase_a/empty.png)

Orbit 使用 4 架飞机、120 Hz 输入；选中机完整进入安全框，机体轴向、尺寸、光照和多机列表正确：

![Phase A four-aircraft orbit](images/phase_a/orbit-4-aircraft.png)

Cockpit 使用显式 737 眼点；前向地平线稳定，视点没有落入机腹、起落架或近裁剪面：

![Phase A cockpit](images/phase_a/cockpit.png)

Free 从当前 Camera3D 世界变换继承；进入后画面无几何穿插，且仍可通过 HUD 和抽屉识别当前飞机：

![Phase A free camera](images/phase_a/free.png)
