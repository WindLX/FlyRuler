# fr_quad.system

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler 六自由度四旋翼的顶层接线。

世界量使用 NED 轴，机体系量使用 FRD 轴；四元数状态为 scalar-first `[w, x, y, z]`，表示 body 相对 NED 的姿态。刚体方程与 SO(3) 积分委托给标准 `RigidBody6DOFQuaternion` 块，本模块只负责装配各物理子系统。

## 公开成员

| 名称                        | 类型 | 定义位置 |
| --------------------------- | ---- | -------- |
| [`QuadSystem`](#quadsystem) | 函数 | 本页     |

## 定义

<a id="quadsystem"></a>

### `QuadSystem`

```python
def QuadSystem(cfg: QuadRotorConfig = _DEFAULT_CONFIG) -> None
```

装配完整被控对象并导出真值与测量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>QuadRotorConfig</code> | <code>_DEFAULT_CONFIG</code> | 四旋翼配置，提供质量、惯量、动力标定、地面接触与传感器噪声参数。 |

> [!NOTE]
>
> 信号流为：电机指令 -> 电机滞后 -> RPM -> 螺旋桨力与力矩；NED 风 -> FRD 相对气流速度 -> 机体阻力；重力与四点地面接触载荷；以上汇总后进入刚体，刚体真值、比力与 RPM 再组成传感器向量。
>
> 根输入端口：
>
> - `motor_cmds`：`(4,)` 归一化电机指令，固定旋翼顺序 `FR, RL, FL, RR`。
> - `wind_ned`：`(3,)` 外部给定 NED 风速，m/s。
> - `sensor_noise`：`(19,)` 固定 19 通道布局的标准化噪声。
>
> 传感器噪声是显式输入，因此确定性、随机与 HITL 调用方共享同一个被控对象。

实现位置：`models/fr_quad/src/fr_quad/system.py:31`
