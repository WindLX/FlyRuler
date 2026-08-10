# System 级自动流形 Jacobian

`fr.jacobian()` 在组合系统中对两个已有物理 Signal 求局部 Jacobian，并把结果作为普通矩阵 Signal 返回。它面向“Controller 需要 Plant 当前局部导数”的场景，例如 INDI 控制分配中的控制效能矩阵，而不是要求 Plant 为每一种 Controller 手工增加导数输出。

```python
@fr.system
def ClosedLoop() -> None:
    plant = Aircraft(name="plant")
    controller = IndiController(name="controller")

    effectiveness = fr.jacobian(
        output=plant.angular_acceleration,
        wrt=plant.actuator_position,
        name="control_effectiveness",
    )
    effectiveness >> controller.effectiveness
```

## 为什么 API 位于 System 层

一个 Block 在声明时只知道自己的局部输入、状态和表达式，无法安全查看 sibling Block、subsystem proxy 或完整的跨层 routing。Jacobian 查询必须等根 SystemIR 完成后才能确认 `output` 是否依赖 `wrt`、需要重放哪些 producer，以及查询是否与 Controller 形成真实代数环。因此 `fr.jacobian()` 只能在 `@fr.system` 构建期间调用；`@fr.block` 内调用会立即返回结构化 diagnostic。

`output` 与 `wrt` 必须是当前 System 可见、具有完整物理路径的 Float Signal。首版不接受临时表达式、多 target、多 `wrt` 或 `xdot` target。若 output 的依赖闭包中不存在 wrt，编译器会报错，而不是返回一个容易掩盖接线错误的零矩阵。

## Euclidean 语义

令输出 $y\in\mathbb{R}^m$，微分坐标 $z\in\mathbb{R}^n$，查询结果为

$$
J_{y,z}=\left.\frac{\partial y}{\partial z}\right|_{(x,\,x_d,\,u,\,p)},\qquad J_{y,z}\in\mathbb{R}^{m\times n}.
$$

操作点是当前 `continuous_fn` / `discrete_fn` 调用中的 `x`、`xd`、`u` 和 `p`。矩阵沿 FlyRuler 公共 ABI 使用 row-major flat storage；通过 `model.y.read()` 读取时恢复为声明的二维 shape。

## SO3 自动切空间坐标

SO3 Signal 不对 quaternion 的 4 个 storage 元素或 rotation matrix 的 9 个 storage 元素独立求导。FlyRuler 自动使用与 RKMK 姿态积分一致的 body-frame、右平凡化局部坐标 $\delta\in\mathbb{R}^3$：

$$
q\oplus\delta=q\otimes\operatorname{Exp}_q(\delta),\qquad R\oplus\delta=R\operatorname{Exp}(\widehat{\delta}).
$$

若 `wrt` 位于 SO3，编译器构造 $f(q\oplus\delta)$ 或 $f(R\oplus\delta)$，并在 $\delta=0$ 求导。因此 quaternion 与 rotation matrix 表示都只贡献 3 列。

若 `output` 位于 SO3，backend 先得到 ambient differential，再自动投影回输出姿态的右切空间。对 scalar-first quaternion $q=[q_w,q_v]$：

$$
\delta\omega=2\operatorname{vec}(q^{-1}\otimes dq)=2\begin{bmatrix}-q_v & q_w I-[q_v]_\times\end{bmatrix}dq.
$$

对 body→NED rotation matrix：

$$
\delta\omega=\operatorname{vee}\!\left(\operatorname{skew}(R^T dR)\right).
$$

因此结果 shape 始终是 `(tangent_size(output), tangent_size(wrt))`：Euclidean 的 tangent size 等于 storage size，而任一种 SO3 storage 的 tangent size 都是 3。只要局部姿态表示连续，$q$ 与 $-q$ 给出相同物理 Jacobian。

## 依赖、调度与代数环

Rust compiler 从 output 反向穿过 Block expression、显式 connection 和 subsystem proxy，并把 wrt 作为微分 cut point。裁剪后的纯 kernel 只重算该导数需要的依赖；其它状态、参数或 operating-point 信号成为 synthetic `Jacobian` Block 的显式依赖。查询结果可以继续 `connect`、`export` 和 `record`。

当 Jacobian 在嵌套 system 内声明时，依赖追踪会在该 system 的公开输入边界停止。例如外部 Plant 输出连接到 `controller::alpha`，而 `controller::alpha` 再连接内部气动 Block，Jacobian leaf 使用的是 `controller::alpha`，不会越过边界直接连接外部 Plant。编译器仍会在根拓扑中看到外部 Plant 到 Controller 的真实依赖，因此不会隐藏代数环；这里只是保证 materialized leaf 遵守“连接两端必须属于同一父 system”的拓扑规则。

`wrt` 的当前值仍然是计算 Jacobian 的输入。若 Controller 生成 wrt，同时 Controller 又依赖此 Jacobian，就形成 `Controller → Plant/wrt → Jacobian → Controller` 的真实代数环，编译器会按普通拓扑规则拒绝。常见修正是对 actuator state 求导、使用上一拍 command、将 Controller 设为离散更新，或以物理状态打断同拍直接反馈；编译器不会为了“得到一个 Jacobian”而隐藏该依赖。

## Backend 行为

| Backend | 实现 | 外层变换 |
| --- | --- | --- |
| JAX | 依赖裁剪 kernel + `jax.jacfwd`；SO3 wrt 对零 tangent closure 求导 | 支持 `jax.jit`、`vmap`、`scan` |
| CasADi | 独立 SX 微分变量 + `ca.jacobian`；SO3 使用同一 Exp/retraction | native、C++、PX4 codegen 自动继承 |
| NumPy | 不提供自动微分 | 编译含查询的模型时抛出 `BackendCapabilityError` |

NumPy 不使用有限差分 fallback，因为步长、尺度和 SO3 扰动约定都会影响结果。需要 NumPy plant 与自动 Jacobian controller 时，应将包含查询的组合系统编译为 JAX/CasADi，或在系统边界显式传入由其它工具计算的矩阵。

## 完整控制器模式

下面的模式让 Plant 保持纯物理接口，同时由组合层决定 Controller 所需导数：

```python
@fr.system
def ControlledAircraft() -> None:
    pilot_command = fr.input("pilot_command", (4,))
    plant = Aircraft(name="plant")
    controller = IndiController(name="controller")

    pilot_command >> controller.reference
    plant.feedback_y >> controller.measurement
    effectiveness = fr.jacobian(
        output=plant.moment_aero,
        wrt=plant.actuator_position,
        name="control_effectiveness",
    )
    effectiveness >> controller.effectiveness
    controller.command >> plant.command
```

如果最后一条连接造成同拍环，应让 `actuator_position` 来自 actuator state 而不是 command 直通输出，或让 Controller 使用离散状态保存上一拍效能矩阵。GTM 与 F-16 的模型回归均验证了从顶层组合系统查询 `3×4` 气动力矩控制效能矩阵的 IR 路由。

## 有效域与限制

- SO3 输入必须是合法姿态：quaternion 非零且应归一化，rotation matrix 应接近右手正交矩阵。FlyRuler 不退回 ambient Jacobian 来掩盖非法姿态。
- Jacobian 只描述当前时刻的局部直接依赖，不是跨离散时间、积分轨迹或闭环 rollout 的导数。
- 接触启闭、硬饱和、`abs/clip` 切换面仍可能没有唯一 Jacobian；自动微分不会改变真实非光滑物理。
- 输出矩阵目前不自动推导复合单位；用户应根据 output/wrt 的单位解释每一行与每一列。
- Hessian、任意 `fr.math` 临时表达式 Jacobian 和多 target 拼接不属于首版 API。

相关页面：[可微建模与奇异点](/guide/differentiable-modeling)、[系统搭建](/guide/system-building)、[Core API](/api/core-api)、[编译器](/dev/core/compiler)、[Codegen 架构](/dev/core/codegen)。
