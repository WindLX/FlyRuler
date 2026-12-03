# fr_gtm.system

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 顶层接线，使用 NED 导航系与 FRD 机体系。

根系统只连接语义化的作动器、风、质量、气动、发动机、刚体与传感器组件；GTM 特有的表格与符号约定留在各自的 Block 内，标准库负责作动器与 6 自由度积分。

## 公开成员

| 名称                      | 类型 | 定义位置 |
| ------------------------- | ---- | -------- |
| [`GTMSystem`](#gtmsystem) | 函数 | 本页     |

## 定义

<a id="gtmsystem"></a>

### `GTMSystem`

```python
def GTMSystem(cfg: GTMConfig = _DEFAULT_CONFIG, *, aero_loads: AerodynamicLoads = aerodynamic_loads) -> None
```

组装默认 25 状态 GTM 被控对象与固定 17 通道物理观测。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>_DEFAULT_CONFIG</code> | GTM 配置，给出几何、发动机、作动器、传感器、气动表与地面接触 参数；<code>is_fullscale</code> 与 <code>aero.mode</code> 在编译期决定派生数据。 |
| <code>aero_loads</code> | <code>AerodynamicLoads</code> | <code>aerodynamic_loads</code> | 气动载荷算法；默认使用 GTM 表格。 |

> [!NOTE]
>
> 根输入 `u(4,)` 为 `[elevator_deg, aileron_deg, rudder_deg, throttle_percent]`，`d(4,)` 驱动四个 Dryden 滤波器，`n(17,)` 提供标准化传感器噪声。所有随机量都由外部输入，因此零输入下系统是确定性的。根输出仅为 y/clean_y，各含 17 个物理反馈通道，不追加命令。闭环控制可直接读取 plant.y；命令从输入 u 读取，独立诊断放在 effects。
>
> 前三个指令通道进入三通道一阶作动器，第四通道直接进入 `Engine` 的可配置油门滞后；油门不再经过作动器，因此 `Root::u[3]` 是命令油门，y/clean_y 的第 16 通道是滞后后的有效油门。

实现位置：`models/fr_gtm/src/fr_gtm/system.py:27`
