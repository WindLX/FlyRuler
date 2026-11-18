# 气动数据与块方程

F-16 的行为几乎全部来自 49 个 pyf16 数据文件（5 个轴与 44 张系数表）。这一章说明这些表怎么读、系数怎么合成，以及其余各块各自算什么。

## 表格的加载与轴

表格以 `.dat` 文本随包分发；构建气动块时按需读取，数值数组通过 `lru_cache` 缓存，插值资源属于每次模型构建：

```python
@lru_cache(maxsize=None)
def load_table(name: str, shape: tuple[int, ...]) -> NDArray[np.float64]:
    raw = load_vector(name)
    expected = int(np.prod(shape))
    if raw.size != expected:
        raise ValueError(f"{name}: expected {expected} values, found {raw.size}")
    return raw.reshape(shape, order="F")
```

`order="F"` 是关键：文件里是按列主序展开的 pyf16 张量，按 C 序重排会让迎角与侧滑角的索引互换。资源必须非空且有限，轴至少两点并严格递增；表值个数与形状不符时直接抛 `ValueError`。缓存数组只读，模型资源在声明时固定，仿真步内不读文件。

轴向量按 `ALPHA1`~`DH2` 命名：

| 轴       | 范围       | 点数 | 用途                     |
| -------- | ---------- | ---- | ------------------------ |
| `ALPHA1` | -20~90 deg | 20   | 覆盖失速后大迎角的主表   |
| `ALPHA2` | -20~45 deg | 14   | 常规迎角范围的前缘襟翼表 |
| `BETA1`  | -30~30 deg | 19   | 侧滑角，非等间距         |
| `DH1`    | -25~25 deg | 5    | 俯仰主操纵表             |
| `DH2`    | -25~25 deg | 3    | 稀疏的偏航与滚转表       |

每张表通过 `_interp` 声明成模型里的插值资源：

```python
def _interp(name, axes, file_name, shape, *args) -> Signal:
    return fr.resource.interpolator(
        name,
        grid_points=[load_axis(axis) for axis in axes],
        values=load_table(file_name, shape),
        method="linear",
    )(*args)[0]
```

插值器名称在模型内必须唯一，因此 `cx0120`、`cz0820`、`eta_dh1` 这类名字同时承担调试定位的作用。坐标用度传入，与轴的单位一致。

## 基准系数

`_hifi_base(alpha_deg, beta_deg, elevator_deg)` 给出基准六分量：

| 系数 | 表                                | 形状        |
| ---- | --------------------------------- | ----------- |
| `CX` | `CX0120_ALPHA1_BETA1_DH1_201.dat` | (20, 19, 5) |
| `CZ` | `CZ0120_ALPHA1_BETA1_DH1_301.dat` | (20, 19, 5) |
| `Cm` | `CM0120_ALPHA1_BETA1_DH1_101.dat` | (20, 19, 5) |
| `CY` | `CY0320_ALPHA1_BETA1_401.dat`     | (20, 19)    |
| `Cn` | `CN0120_ALPHA1_BETA1_DH2_501.dat` | (20, 19, 3) |
| `Cl` | `CL0120_ALPHA1_BETA1_DH2_601.dat` | (20, 19, 3) |

再查一次升降舵取 0 的基准，两者之差就是前缘襟翼增量：

```python
cx, cz, cm, cy, cn, cl = _hifi_base(alpha_deg, beta_deg, elevator)
cx0, cz0, cm0, cy0, cn0, cl0 = _hifi_base(alpha_deg, beta_deg, 0.0)
lef_coeff = fr.math.vector(
    [cx_lef - cx0, cz_lef - cz0, cm_lef - cm0, cy_lef - cy0, cn_lef - cn0, cl_lef - cl0]
)
```

## 增量项

阻尼导数按迎角查表，共九项，分别对应 `q`、`r`、`p` 三个角速度通道：`CX/CZ/Cm` 用 `q`，`CY/Cl/Cn` 各用 `r` 与 `p`。带襟翼时再取九张 `ALPHA2` 上的修正表，用 `dlef` 混合。

副翼与方向舵也走差分：`CY/CN/CL` 的副翼项取原始表减基准，前缘襟翼变体再减去基准与无襟翼副翼项，方向舵项取 `_r30` 表减基准。归一化后进入总系数：

```python
dail = aileron / 21.5
drud = rudder / 30.0
dlef = 1.0 - d_lef_deg / 25.0
vt = fr.math.max(tas_mps, Speed.FPS_TO_MPS * 0.01)
cbar_2vt = const.c_bar / (2.0 * vt)
b_2vt = const.b / (2.0 * vt)
```

另有 `eta_el`（升降舵效率，随 `DH1` 查表）、`delta_cm`、`delta_cnbeta`、`delta_clbeta` 三张 brett 修正表按迎角查。总系数中的耦合项把重心位置直接写进方程：

```python
cm_tot = (
    cm * eta_el
    + cz_tot * (const.x_cg_r - const.x_cg)
    + lef_coeff[2] * dlef
    + cbar_2vt * (damping[6] + damping_lef[6] * dlef) * q
    + delta_cm
)
cn_tot = (
    cn
    + lef_coeff[4] * dlef
    - cy_tot * (const.x_cg_r - const.x_cg) * (const.c_bar / const.b)
    + (cn_a20 + cn_a20_lef * dlef) * dail
    + cn_r30 * drud
    + b_2vt * (damping[7] + damping_lef[7] * dlef) * r
    + b_2vt * (damping[8] + damping_lef[8] * dlef) * p
    + delta_cnbeta * beta_deg
)
```

`x_cg_r - x_cg` 是力矩参考点到重心的距离，改这两个常量会同时移动 `Cm` 与 `Cn`。

## 大气与载荷

大气有两套口径，由整机工厂 `F16Config.default(atmosphere=...)` 统一选择： `components/airdata.py` 集中管理空气数据语义，`atmosphere_si` 为气动与 LEF 选择同一套符号表达式，`initial_lef` 使用显式宿主数值计算构造平衡初值；两种实现保持相同的温度转折、标准大气截断和压力比。大气结果类型只在这里定义，气动载荷结果类型由 `components/aero.py` 持有。

| 口径 | 实现 | 要点 |
| --- | --- | --- |
| `pyf16` | `pyf16_atmos_si` | `rho0=2.377e-3`，`tfac = 1 - 0.703e-5*alt_ft`，35000 ft 以上温度固定 390 R，否则 `519*tfac`，`ps = 1715*rho*temp` |
| `atmos76` | `atmos76_si` | 复用 std 的 `atmos76` 标准大气 |

系数乘动压与参考面积得到载荷，系数顺序在装配处映射回 FRD：

```python
qbar_s = atmosphere.qbar_pa * cfg.s
force = fr.math.vector([coefficients[0], coefficients[3], coefficients[1]]) * qbar_s
moment = fr.math.vector(
    [
        coefficients[5] * qbar_s * cfg.b,
        coefficients[2] * qbar_s * cfg.c_bar,
        coefficients[4] * qbar_s * cfg.b,
    ]
)
```

即 `X=CX`、`Y=CY`、`Z=CZ`，力矩用 `Cl` 配翼展、`Cm` 配平均气动弦、`Cn` 配翼展。

气流角与空速由相对气流得到：`body_vel_to_aero_regularized(vel_body - wind_uvw, speed_epsilon=1e-3)`，随后把迎角与侧滑角裁剪到配置限幅（+45°/-20°、±30°）。

不确定度以逐项乘子的形式进入：`coefficient_scale = 1 + clip(coefficient_unc, ±relative_limit)`，零扰动时精确保留标称查表结果。

## 其余块

| 块 | 方程要点 |
| --- | --- |
| `LeadingEdgeFlap` | `feedback = feedback_state + 2*alpha_deg`；`feedback_state_dot = (alpha_deg - feedback)*7.25`；`command_deg = clip(1.45 + 1.38*feedback - 9.05*qbar_pa/ps_pa, 0, 25)`；`lef_dot = clip((command_rad - lef)/0.136, ±25°/s)` |
| `F16Propulsion` | `thrust_unc` 裁剪后乘推力，`force_body = [thrust*(1+unc), 0, 0]` |
| `F16Mass` | 质量与六个惯量分量按相对扰动缩放，镜像分量共享扰动以保持对称；行列式与逆用闭式 |
| `F16Sensor` | 23 通道 `clean` 顺序为位置、NED 速度、欧拉角、陀螺、比力、迎角、侧滑角、TAS、动压、控制；`measurement = clean + noise*vector(flat_std())` |
| `F16Wind` | 稳态风经风切变后与 Dryden 输出相加；Dryden 输入速度用机体系速度模长，紊流由 `turbulence_level > 1e-3` 门控 |

## 参数从哪儿来

19 个运行时参数没有独立声明文件，路径由各块内的 `fr.param` 决定：气动块的 `coefficient_unc`、质量块的 `mass_unc`/`inertia_unc`、推进块的 `thrust_unc`、风块的三个参数与 Dryden 的两个尺度参数。块的构造参数（几何、限幅、通道标准差）来自各自局部配置，编译期烘进生成代码，运行期不可改。

## 相关页面

- [装配与语义边界](/dev/components/f16/01-architecture)：块之间的接线
- [验证与扩展](/dev/components/f16/03-verification)：改表之后跑什么
- [块 API](/api/f16/components/index)：各块的输入输出签名
