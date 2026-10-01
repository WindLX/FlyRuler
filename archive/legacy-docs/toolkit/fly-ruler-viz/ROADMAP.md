# FlyRuler 三维可视化 — 产品说明与开发路线图

本文档是 `fly-ruler-viz` 的总体开发规划。`fly-ruler-viz` 是基于 Godot 4.7、严格类型 GDScript 与 Rust GDExtension 的飞行仿真三维可视化前端，面向 FlyRuler 生态。

## 1. 产品定位

`fly-ruler-viz` 是一个**导播风格的三维场景渲染器**，用于展示飞行仿真数据。它本身不运行飞行动力学，而是消费由 `fly_ruler_proto` 发送端产生的状态数据，并以实时、可回放、可录像、多机协同的方式进行可视化，包含电影级摄像机、飞机仪表与环境特效。

三种核心运行模式：

- **实时模式**：通过 UDP 服务器实时接收状态更新。
- **回放模式**：加载已持久化的会话数据，并支持时间轴拖动。
- **录像模式**：将当前实时或回放会话捕获到磁盘。

## 2. 功能需求

### 2.1 核心数据管线

- 通过场景内 `FlyRulerRuntime` GDExtension 同时管理 UDP 数据面、回放内核和 loopback Web management。
- 订阅一次性、多机一致的 `FlyRulerFrameSnapshot`；不对每架飞机执行动态轮询。
- 支持任意数量的飞行器；根据 `spawn`/`despawn` 事件生成/销毁视觉实例。
- 当渲染帧率高于数据更新频率时，在状态样本之间进行插值。
- 通过异步 operation ID 调用 `save_session` / `load_session`，由后台 runtime 执行磁盘操作。
- 实时和回放共享 core 的 `PlaybackController`；Web 控制台与 3D 场景观察同一 cursor/revision。

### 2.2 飞行器渲染

- 每个飞行器使用可配置的 `PackedScene` 模型进行渲染。
- 每帧应用状态中的位置与姿态。
- 可选的舵面与推进可视化：副翼、升降舵、方向舵和襟翼读取 `AircraftState.control_surfaces`，油门、转速与喷口效果读取 `AircraftState.propulsors`，再按本地模型配置映射到节点或骨骼。
- 可选的每机 Gizmos：
  - 机体坐标轴（X-前、Y-右、Z-下，或项目约定）
  - 地面坐标轴
  - 气流坐标轴
- 可选航迹线（开关控制）。
- 可选选中高亮 / 描边。

### 2.3 模型与配置系统

- 根据飞行器的 `name` 或 `toml_config` 字段匹配模型场景。
- 本地 schema-versioned TOML 机型库定义模型 wrapper、相机锚点、受控 HUD panel 和白名单数据源；内置配置位于 `res://aircraft/profiles/`，用户覆盖位于 `user://aircraft_profiles/`：
  - `model_scene`：FBX/glb PackedScene 路径
  - `scale`：单位换算系数
  - `control_surface_bones` 或 `node_paths`：如何驱动舵面
  - `gizmo_offset`、`trail_color`、`outline_color`
- 无匹配预设时回退到默认标记。

### 2.4 摄像机系统

采用 **[Phantom Camera](https://github.com/ramokz/phantom-camera)**（Godot 4 的 Cinemachine 风格插件）管理摄像机。

三种主要模式：

1. **驾驶舱 / 飞行员视角**
   - 摄像机刚性固定在飞行器上某一点（例如机长眼点位置）。
   - 鼠标/触控板控制头部转动；支持一键回正。
   - 只有旋转，没有平移。
2. **环绕 / 跟踪视角**
   - 以选中飞行器为中心的弹簧臂环绕。
   - 鼠标拖动进行偏航/俯仰环绕；滚轮调整距离。
   - 摄像机自动跟随飞行器位置；可选是否跟随飞行器旋转。
3. **自由视角**
   - 编辑器式飞行摄像机：WASD + QE + 右键拖拽观察 + 滚轮调速。
   - UI 飞行器列表可点击切换回“环绕模式”并聚焦该飞行器。
   - 点击三维飞行器也可选中它。

模式切换使用 Phantom Camera 的优先级混合过渡。

### 2.5 HUD / 仪表叠加层

采用航空风格的扁平化仪表面板，渲染在 CanvasLayer 上。各组件根据本地 HUD 配置动态启用；规范飞行状态读取 `AircraftState`，模型内部量读取预注册的 telemetry stream。

核心仪表：

- 姿态仪（人工地平仪）
- 空速带（TAS / EAS，来自 `derived`）
- 高度带
- 航向条 / 罗盘
- 垂直速度指示器
- 导航地图（小地图，显示飞行器图标与航迹）
- 气压设定
- 舵面 / 飞控位置指示器
- 发动机 / 油门仪表
- 转弯协调仪 / 陀螺仪
- 迎角 / 侧滑角 / 航迹角读数

设计风格：深色毛玻璃风格、高对比度指针、矢量/UI 绘制（MVP 阶段无需贴图）。

### 2.6 回放与录像

- **回放控制**：播放、暂停、单步前进/后退、时间轴拖动、播放速度（0.25×–4×）。
- 回放时间源：已加载 `TimeSeriesStore` 的时间范围。
- 回放时在状态样本之间插值。
- **录像**：通过 UI 触发 `save_session` 将实时 UDP 流捕获到磁盘。
- 会话浏览器：列出已保存会话、加载选中会话、删除会话。

### 2.7 环境与视觉特效

- 天空着色器（程序化天空 / 渐变 / 简单云层）。
- 雾/大气散射，用于隐藏远处地平线避免穿帮。
- 地面参考：可选纹理平面或低细节地球曲面近似。
- 飞行器特效：
  - 尾迹 / 发动机排气粒子
  - 热扰动 / 加力着色器（可选）
- PBR 飞行器材质调优；描边通过后处理或反向外壳实现。
- 光照：方向光太阳 + 环境光；支持时间-of-day 色调。

### 2.8 设置页面与应用 UI

- 设置面板：
  - 网络绑定地址 / 端口
  - 画质预设、阴影距离、雾浓度
  - 默认摄像机模式与灵敏度
  - HUD 组件默认值
  - 录像保存目录
- 主 UI：
  - 顶部栏：模式（实时 / 回放）、播放/暂停/拖动、录像按钮、设置
  - 飞行器列表面板：颜色编码、聚焦按钮、可见性开关
  - 摄像机模式选择器
  - 状态栏：服务器地址、活跃会话、FPS

## 3. 架构

```text
Godot 场景树
│
├─ Main (Node3D)
│  ├─ RuntimeController       （GDExtension 生命周期）
│  ├─ SnapshotAdapter         （native snapshot 类型边界）
│  ├─ AircraftManager         （生成/销毁、模型映射、选择）
│  ├─ CameraController        （Phantom Camera 三机位）
│  ├─ World/AircraftLayer     （视觉实例）
│  └─ UI/CanvasLayer          （HUD、飞机抽屉、空状态）
│
数据来源
└─ FlyRulerRuntime：统一实时、回放与 management 时间线
```

- GDScript 是场景、相机与 UI 逻辑的唯一语言；Rust 仅通过 GDExtension 提供协议 runtime。
- `FlyRulerRuntime` 只在 typed GDScript runtime adapter 中通过 `ClassDB.instantiate` 创建。

## 4. 开发路线图

### 阶段 A — 核心三维可视化（基础）

目标：实现稳定的多机实时渲染，包括正确姿态、跟随摄像机与基础 HUD。

- A1 以 typed GDScript 重建主场景和功能边界。
- A2 实现 `RuntimeController` 与 `SnapshotAdapter`：启动/停止 runtime、消费不可变快照、发出类型化事件。
- A3 实现 `AircraftManager`：
  - 按 ID 生成/销毁视觉实例
  - 从配置文件查找模型预设
  - 位置/姿态插值
- A4 集成 **Phantom Camera** 插件；实现围绕选中飞行器的环绕模式。
- A5 实现简易自由摄像机模式（鼠标/键盘控制）。
- A6 实现驾驶舱摄像机模式（每个模型预设中硬编码眼点偏移）。
- A7 实现基础 HUD：姿态仪、空速/高度读数。
- A8 添加飞行器列表面板与选择/聚焦逻辑。
- A9 使用两个 Python 客户端验证多机场景。

交付物：实时模式可用；可切换摄像机；基础 HUD 可见。

### 阶段 B — 回放与录像

目标：加载持久化会话、拖动时间、录制实时流。

- B1 实现 `SessionManager` 抽象：
  - `ITimeSource`，包含 `LiveTimeSource` 与 `ReplayTimeSource`
  - 统一 API：`Now`、`IsPlaying`、`Speed`、`Seek`
- B2 实现回放 UI：时间轴滑块、播放/暂停/单步、速度按钮。
- B3 通过 `load_session` 从磁盘加载会话；构建每机时间序列。
- B4 回放时在样本间插值状态。
- B5 录像：从 UI 触发 `save_session`，按时间戳自动命名。
- B6 会话浏览器：列出/删除已保存会话。
- B7 验证 实时 → 录制 → 重载 → 回放 的完整闭环。

交付物：用户可以录制实时会话并用时间轴回放。

### 阶段 C — 高级 HUD 与飞行器细节

目标：完整仪表面板与可动舵面飞行器。

- C1 接入标准 `ControlSurfaceState`、`PropulsorState`、含 Euler 角的 `DerivedState` 与 schema-first telemetry；HUD 布局和选定仪表保留在可视化端本地配置中。
- C2 实现模型舵面驱动：将 `control_surfaces` 映射到 FBX 中的命名节点/骨骼，并按稳定 `propulsor_id` 映射推进效果。
- C3 添加 Gizmos：机体/地面/气流坐标轴，可开关。
- C4 实现完整 HUD 套件（空速带、高度带、航向条、VSI、地图、发动机仪表等）。
- C5 HUD 布局配置：按飞行器或全局预设；可启用/禁用仪表。
- C6 添加航迹线（Line3D / MeshLine），支持颜色与长度设置。
- C7 添加选中描边 / 高亮。

交付物：飞行器外观真实；HUD 完整；Gizmos 与航迹可用。

### 阶段 D — 环境与视觉打磨

目标：具有大气与特效的电影级场景。

- D1 将蓝色盒子天空盒替换为程序化天空着色器。
- D2 添加指数雾 / 大气散射。
- D3 添加地面参考平面或低多边形地球块。
- D4 添加太阳/光照控制（时间-of-day 色调）。
- D5 添加发动机排气 / 尾迹粒子系统。
- D6 调优飞行器 PBR 材质与描边着色器。
- D7 添加性能分析工具与画质预设。

交付物：场景视觉打磨；远处雾效避免地平线穿帮。

### 阶段 E — 设置与应用完善

目标：生产级用户体验与配置。

- E1 实现设置面板并持久化用户配置。
- E2 添加画质预设与运行时切换。
- E3 添加键位自定义。
- E4 添加错误弹窗与连接状态指示。
- E5 添加加载/启动画面。
- E6 编写用户文档与运维手册。
- E7 扩展 typed GDScript 单元测试、场景测试与无头 Godot 集成测试。

交付物：完整的可交付应用程序。

## 5. 数据模型假设

本规划假设 `fly_ruler_proto` 的状态字典提供：

- `position`、`velocity`、`attitude`、`angular_velocity`、`derived`、`control_surfaces`、`propulsors` 和 `linear_acceleration_body`
- 请求外层 timestamp 作为仿真时间；`DerivedState` 中的 quaternion 派生 Euler 角用于显示，但 quaternion 仍是权威姿态
- `spawn` 事件包含 `name`、`toml_config` 与固定 telemetry schemas；模型诊断量通过相应 stream 发布
- HUD、摄像机眼点、节点绑定和模型提示属于本地可视化配置，不进入飞行器状态协议

## 6. 技术选型

| 领域 | 选择 | 理由 |
|------|------|------|
| 引擎 | Godot 4.7 Forward+ | Vulkan 桌面渲染；GDScript 场景层 |
| 摄像机 | Phantom Camera | Cinemachine 风格跟随/环绕/混合；支持 3D follow 与 third-person |
| 网络与回放 | `fly_ruler_proto` `FlyRulerRuntime` GDExtension | 后台复用 kernel；主线程只消费不可变快照 |
| UI | Godot CanvasLayer + typed GDScript Control | 引擎原生；主题灵活 |
| HUD 绘制 | 自定义 `_Draw` / 基于 Mesh 的仪表 | 矢量、可缩放、风格化 |
| 航迹 | ImmediateGeometry3D / Line3D / 自定义 MeshLine | Godot 原生，无需外部资源 |
| 环境 | 程序化天空着色器 + 雾 | 避免大型贴图资源 |
| 描边 | 反向外壳或后处理 | 视性能目标而定 |
| 配置 | JSON 文件 + `ConfigFile` | 简单、可版本控制、易编辑 |

## 7. 验证策略

- **手动端到端**：启动 Godot，运行一个或两个 Python 客户端，确认视觉与 HUD 更新。
- **回放闭环**：录制会话，重新加载，拖动时间，对比状态值。
- **摄像机切换**：验证三种模式及其过渡。
- **性能**：在目标硬件上，4 架飞行器并开启航迹时保持 60 FPS。

## 8. 风险与应对

| 风险 | 应对措施 |
|------|----------|
| Phantom Camera 版本与 Godot 4.7 不兼容 | 固定已验证的 GDScript runtime，并通过真实 Vulkan 场景测试升级 |
| FBX 模型单位/轴向不一致 | 使用每个预设的 `scale` 与 `rotation_offset` |
| 不同模型的内部诊断量不同 | 使用 spawn 时预注册的 telemetry schema，按稳定 stream/field ID 读取 |
| 回放插值精度不足 | 姿态用 slerp，位置用 lerp；尊重时间戳边界 |
| 大范围状态查询导致卡顿 | 加载时只读取完整会话一次；回放索引保持指针 |

## 9. 完成标准

项目完成时，应满足：

- 实时模式能以正确姿态与可动舵面渲染多架飞行器。
- 回放模式可加载、播放、暂停、拖动、调速。
- 录像可捕获并后续回放会话。
- 三种摄像机模式可用，并支持平滑切换。
- HUD 显示所有要求的仪表，且可配置。
- 环境包含天空、雾、地面参考与飞行器特效。
- 设置可跨会话持久化，网络/配置选项可在 UI 中编辑。
