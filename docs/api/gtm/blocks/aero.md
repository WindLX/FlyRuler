# fr_gtm.blocks.aero

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 大气、空速与气动载荷 Block。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`AeroResult`](#aeroresult)               | 类   | 本页     |
| [`aerodynamic_loads`](#aerodynamic_loads) | 函数 | 本页     |
| [`Aero`](#aero)                           | 函数 | 本页     |

## 定义

<a id="aeroresult"></a>

### `AeroResult`

```python
class AeroResult(NamedTuple)
```

气动系数与 FRD 载荷结果。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>coefficients</code> | <code>Signal</code> | 六元气动系数，顺序为 <code>[CX, CY, CZ, Cl, Cm, Cn]</code>。 |
| <code>force</code> | <code>Signal</code> | 机体系气动力，单位 N。 |
| <code>moment</code> | <code>Signal</code> | 机体系气动力矩，单位 N·m。 |
| <code>reynolds</code> | <code>Signal</code> | 雷诺数，无量纲。 |

<a id="aeroresult-coefficients"></a>

#### `coefficients`

```python
coefficients: Signal
```

实现位置：`models/fr_gtm/src/fr_gtm/blocks/aero.py:27`

<a id="aeroresult-force"></a>

#### `force`

```python
force: Signal
```

实现位置：`models/fr_gtm/src/fr_gtm/blocks/aero.py:28`

<a id="aeroresult-moment"></a>

#### `moment`

```python
moment: Signal
```

实现位置：`models/fr_gtm/src/fr_gtm/blocks/aero.py:29`

<a id="aeroresult-reynolds"></a>

#### `reynolds`

```python
reynolds: Signal
```

实现位置：`models/fr_gtm/src/fr_gtm/blocks/aero.py:30`

实现位置：`models/fr_gtm/src/fr_gtm/blocks/aero.py:17`

<a id="aerodynamic_loads"></a>

### `aerodynamic_loads`

```python
def aerodynamic_loads(cfg: GTMConfig, *, altitude: Signal, mach: Signal, qbar: Signal, alpha: Signal, beta: Signal, tas: Signal, pqr: Signal, actuators: Signal, c_static_unc: Signal, c_e_unc: Signal, c_a_unc: Signal, c_r_unc: Signal) -> AeroResult
```

把静态、操纵与动导系数合成为 FRD 载荷。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | GTM 配置，提供气动表、参考面积/长度与力矩参考点。 |
| <code>altitude</code> | <code>Signal</code> | <code>—</code> | 几何高度，单位 m。 |
| <code>mach</code> | <code>Signal</code> | <code>—</code> | 马赫数，无量纲。 |
| <code>qbar</code> | <code>Signal</code> | <code>—</code> | 动压，单位 Pa。 |
| <code>alpha</code> | <code>Signal</code> | <code>—</code> | 迎角，单位 deg。 |
| <code>beta</code> | <code>Signal</code> | <code>—</code> | 侧滑角，单位 deg。 |
| <code>tas</code> | <code>Signal</code> | <code>—</code> | 真空速，单位 m/s。 |
| <code>pqr</code> | <code>Signal</code> | <code>—</code> | 相对气流的机体系角速率，单位 rad/s。 |
| <code>actuators</code> | <code>Signal</code> | <code>—</code> | 四个作动器位置 <code>[elevator, aileron, rudder, throttle]</code>， 角度单位 deg，油门单位 %。 |
| <code>c_static_unc</code> | <code>Signal</code> | <code>—</code> | 六个静态系数的相对不确定性增量。 |
| <code>c_e_unc</code> | <code>Signal</code> | <code>—</code> | 三个升降舵系数的相对不确定性增量。 |
| <code>c_a_unc</code> | <code>Signal</code> | <code>—</code> | 六个副翼系数的相对不确定性增量。 |
| <code>c_r_unc</code> | <code>Signal</code> | <code>—</code> | 六个方向舵系数的相对不确定性增量。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>AeroResult</code> | 六元系数、机体系力（N）、机体系力矩（N·m）与雷诺数。 |

> [!NOTE]
>
> 力系数占前三个通道，力矩系数使用参考长度 `[b, Cbar, b]`；最后的 `arm x force` 把载荷从气动参考点平移到配置的重心。

实现位置：`models/fr_gtm/src/fr_gtm/blocks/aero.py:345`

<a id="aero"></a>

### `Aero`

```python
def Aero(cfg: GTMConfig) -> None
```

计算相对气流空速与 GTM 气动力/力矩。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | GTM 配置，提供气动表、参考几何、力矩参考点与运行时系数 不确定性的顺序。 |

> [!NOTE]
>
> 位置与速度使用 NED/FRD 国际单位制。GTM 气动查表坐标保留度，因此 alpha/beta 在本 Block 边界处换算。动导分解前会先减去突风角速度。

实现位置：`models/fr_gtm/src/fr_gtm/blocks/aero.py:407`
