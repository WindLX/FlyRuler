# 阶段 C — 四旋翼工程 HUD 与飞行器细节

**目标**：以国际单位制呈现四旋翼最关键的飞行、姿态和推进信息，并保持视野中心通透。固定 UI 结构使用 `.tscn`，GDScript 只更新动态数据和自绘刻度。

## C1 扩展客户端数据

### 设计背景

舵面角度使用 `AircraftState.control_surfaces`，推进器状态使用 `AircraftState.propulsors`，常用空气数据、Euler 角和导航量使用 `DerivedState`。模型内部诊断量通过 spawn 时预注册的 telemetry schema 发布；HUD 布局属于客户端配置，不进入飞行器状态协议。

### Python client 扩展

修改 `examples/client_example.py`，支持通过命令行参数发送：

```bash
python client_example.py --control-surfaces aileron=0.1,elevator=-0.05 --throttle 0.8
```

### 数据边界

- `ControlSurfaceState`：aileron/elevator/rudder/flaps/spoilers。
- `PropulsorState`：稳定 propulsor ID、类型、可选槽位、油门、RPM、桨距、推力和扭矩。
- `DerivedState`：空速、气动角、载荷、导航量和 Z-Y-X Euler 角。
- Telemetry stream：控制器、传感器和运行时诊断量。
- Godot 本地资源：HUD 组件、布局、颜色和显示偏好。

---

## C2 实现模型舵面驱动

### 配置扩展

在 `aircraft_presets.json` 中增加舵面节点路径：

```json
{
  "control_surfaces": {
    "aileron_left": {
      "node_path": "Model/wing_l/aileron_l",
      "axis": "x",
      "scale": 1.0
    },
    "elevator": {
      "node_path": "Model/tail/elevator",
      "axis": "x",
      "scale": 1.0
    }
  }
}
```

### 驱动逻辑

- 每帧读取 `control_surfaces` 中的舵面值。
- 通过 `GetNode<Node3D>(nodePath)` 获取舵面节点。
- 根据 `axis` 和 `scale` 设置本地旋转。
- 使用 Lerp 平滑过渡，避免抖动。

### 骨骼驱动

如果 FBX 模型使用骨骼动画：
- 获取 `Skeleton3D` 节点。
- 使用 `SetBonePoseRotation(boneIdx, quaternion)`。
- 配置中改为 `bone_name` 而非 `node_path`。

### 调试工具

- 在编辑器或运行时显示当前舵面角度（Gizmos 或 HUD）。
- 未找到节点时输出警告。

---

## C3 添加 Gizmos

### 坐标系定义

- **机体坐标轴**：X-前，Y-右，Z-下（NED 约定）。
- **地面坐标轴**：X-北，Y-东，Z-下。
- **气流坐标轴**：X-速度方向，Y-右翼，Z-下。

### Gizmo 实现

- 使用 `ImmediateMesh` 或 `MeshInstance3D` 绘制三条带颜色箭头：
  - X：红
  - Y：绿
  - Z：蓝
- 挂载到每架飞行器下，默认隐藏。
- 通过 UI 复选框或快捷键切换显示。

### 数据需求

- 机体轴直接来自飞行器姿态。
- 地面轴固定。
- 气流轴需要 `velocity` 向量，从状态中提取。

### 开关

- 全局开关：显示/隐藏所有 Gizmos。
- 每机开关：在飞行器列表面板中为每架添加 Gizmo 按钮。

---

## C4 四旋翼专用 HUD

### 已实现仪表

- 顶部中央航向带：使用 `derived.chi`，缺失时使用姿态偏航角。
- 左上导航罗盘：以当前航向朝上绘制 N/E/S/W 方位、选中飞机符号、自动量程和本次飞行的二维航迹。
- 左下速度带：显示水平地速，单位 `m/s`。
- 右下高度与垂直速度带：分别显示 `m` 和 `m/s`。
- 左下四电机面板：FL/FR/RL/RR 四个竖直填充槽显示 RPM；油门命令以琥珀标记线显示；附带各电机推力、总推力、平均命令和最大 RPM 偏差。量程和通道来源由本地 Quad TOML Profile 配置，当前 `fr_quad` 满量程为 10,700 rpm。
- 右上姿态轴球：独立 `SubViewport` 中绘制固定 NED 轴、随姿态旋转的机体系和由 alpha/beta 确定的气流系；同时显示数值姿态和角速度。
- 右上姿态轴球下方的紧凑空气数据与载荷面板：Quad 与客机共用，显示协议已有的动压和法向过载。静压与空气温度暂不实现，不修改 Proto schema，也不根据高度静默套用标准大气估算。

所有线性量使用国际单位制，角度和 RPM 保留航空工程常用单位。Mach、襟翼、扰流板、燃油和活塞发动机仪表不进入四旋翼默认 HUD。

### 数据与刷新约束

- `SnapshotAdapter` 是 native snapshot 的唯一边界，显式投影 `DerivedFrameData`、`ControlSurfaceFrameData` 和 `PropulsorFrameData`。
- UI 只消费选中飞机的类型化 `AircraftFrameData`，不得通过 Dictionary 或动态属性读取协议对象。
- 仪表跟随渲染插值后的姿态；新 revision、seek、重生和 stale 恢复沿用 AircraftVisual 的插值重置规则。
- 缺失的可选字段显示 `—`，不伪造零值。stale 状态统一降低饱和度并显示红色状态提示。
- 低于最大 RPM 10% 时不进行电机不平衡告警，避免启停阶段误报。

---

## C5 HUD 布局与视觉配置

- 固定布局由 `flight_instruments.tscn`、`navigation_compass.tscn`、`quad_motor_panel.tscn`、`motor_rpm_bar.tscn` 和 `attitude_axis_ball.tscn` 声明，禁止在脚本中生成静态面板树。
- 客机左下设备组依次排列速度带、双发面板和舵面面板；底部中央不放置实体面板，保持主视野通透。
- 本地 Aircraft Profile 只选择受控的固定面板并配置白名单数据通道；HUD 布局仍由 `.tscn` 声明，不写入协议或远端 spawn 配置。
- HUD 总开关和 UI scale 属于独立 `visual-settings.cfg`，不重启 Proto runtime。
- 1280×720、1920×1080 和 2560×1440 使用相同锚点与安全边距；中心视野不得被仪表覆盖。

---

## C6 添加航迹线

### 实现方式

- 每个 `AircraftVisual` 拥有独立 `AircraftTrack3D`，只在源 timestamp 推进时采样，重复快照、stale 样本和非有限位置不会污染历史。
- playback revision 变化时清空历史；飞机 despawn 后轨迹随实例释放，不把旧会话轨迹带入新飞行。
- 3D 航迹使用带顶点年龄透明度的交叉 ribbon mesh，在水平和侧向观察时都保持可读；罗盘复用同一组世界坐标点并投影为 heading-up 二维航迹。
- MAP 与 3D 是每架飞机的独立开关，位于飞机抽屉中；关闭飞机模型可见性不会强制关闭该飞机的 3D 航迹。
- 每架飞机拥有独立 `AircraftTrackStyle`，抽屉可修改颜色、SOLID/DASHED/DOTTED 线型和 1–6 的粗细；罗盘和 3D ribbon 同时应用该样式，不修改共享材质资源。

### 配置

- 默认关闭 MAP 与 3D 航迹，用户按飞机手动启用。
- 当前最大历史长度为 4096 点，最短采样间隔 50 ms、最短位移 0.25 m；这些是可测试的视觉组件属性，不进入 Proto TOML。

### 性能

- 按源时间和位移阈值降采样，不依赖渲染帧率，因此 15/30/60/120 Hz 输入具有一致语义。

---

## C7 添加选中描边 / 高亮

### 方案对比

| 方案 | 优点 | 缺点 |
|------|------|------|
| 反向外壳（Inverted Hull） | 简单、无需后处理 | 对复杂模型效果一般 |
| 后处理 Outline | 效果好、可控 | 需要自定义 shader 或屏幕空间处理 |
| 材质 Emission 增强 | 最简单 | 不够像描边 |

### 阶段 C 实现

- 选中时给模型根节点添加一个 `MeshInstance3D` 子节点，使用反向外壳材质。
- 或在材质上临时提高 emission。
- 描边颜色与飞行器颜色一致。

---

## 阶段 C 交付物

1. Python client 可发送舵面/油门/HUD 配置。
2. 飞行器模型舵面可动。
3. Gizmos 可开关。
4. 四旋翼 SI HUD、四电机状态面板和三坐标系姿态轴球实现。
5. 航迹线可配置。
6. 选中描边/高亮。

## 阶段 C 关键文件

- `features/runtime/derived_frame_data.gd`
- `features/runtime/control_surface_frame_data.gd`
- `features/runtime/propulsor_frame_data.gd`
- `features/ui/instruments/flight_instruments.tscn`
- `features/ui/instruments/quad_motor_panel.tscn`
- `features/ui/instruments/motor_rpm_bar.tscn`
- `features/ui/instruments/attitude_axis_ball.tscn`
- `features/aircraft/aircraft_profile.gd`
- `features/aircraft/aircraft_profile_registry.gd`
- `aircraft/profiles/fr_quad.toml`
- `aircraft/profiles/boeing_737_800.toml`
- `aircraft/profiles/f16_fighting_falcon.toml`
- `aircraft/profiles/flyruler_evtol.toml`
- `examples/client_example.py`

## C8 本地机型 Profile 库

飞行器可视化由带严格 schema 版本的本地 TOML 配置。内置 Profile 位于 `res://aircraft/profiles/`，用户覆盖位于 `user://aircraft_profiles/`，仅在应用启动时加载。spawn 配置只提供 `[aircraft].model` 匹配键，不能选择任意场景、脚本、表达式或 UI 资源。

HUD 目录固定为 `common_flight`、`quad_rotors`、`twin_engine`、`airliner_actuators`、`single_engine`、`fighter_actuators`、`evtol_propulsion` 和 `evtol_actuators`。每个面板都是固定 `.tscn`；Profile 通道只把已知槽位绑定到白名单 snapshot 字段，缺失值保持 `N/A`。

当前 Boeing 737-800 Profile 通过 `res://models/airliners/boeing_737_800/boeing_737_800_visual.tscn` 使用由 `/home/windlx/Documents/Blender/737-800/737-800_pbr.blend` 生成的 PBR GLB。`Boeing737Animator` 将 propulsor 1/2 绑定到左右发动机风扇，将 snapshot 中的左右副翼、升降舵和方向舵绑定到保留的命名 pivot，并根据标准起落架 event 执行 Blender 定义的“旋转收放 → 平移/缩放入舱 → 舱门闭合”三阶段序列。当前 Blender 资产没有襟翼与扰流板 pivot，因此两者仍只显示 HUD 数据。

FlyRuler eVTOL Profile 使用 `/home/windlx/Documents/Blender/eVTOL/evtol_pbr.blend` 导出的 PBR GLB。`EvtolAnimator` 将 propulsor 1–4 绑定到四个升力桨并保留相邻桨反向旋转，将 propulsor 5 绑定到尾部推进桨；左右副翼、升降舵和双方向舵均直接消费 snapshot。专用 HUD 使用五个推进器柱形仪表和四个舵面仪表，模拟头部摄像机眼点由 Profile 显式配置，不从模型原点推断。
