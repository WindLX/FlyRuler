# fr_quad.components.mass

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

可在运行时调整的质量特性，用于鲁棒性与蒙特卡洛研究。

## 公开成员

| 名称                                | 类型 | 定义位置 |
| ----------------------------------- | ---- | -------- |
| [`MassConfig`](#massconfig)         | 类   | 本页     |
| [`MassProperties`](#massproperties) | 函数 | 本页     |

## 定义

<a id="massconfig"></a>

### `MassConfig`

```python
class MassConfig(BaseModel)
```

标称质量、FRD 重心惯量与局部相对扰动上界。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>model_config</code> | — | 冻结局部结构并拒绝未知字段的 Pydantic 校验策略。 |
| <code>mass</code> | <code>float</code> | 标称质量，kg，有限正数。 |
| <code>inertia</code> | <code>tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]</code> | 对称正定惯量张量，kg*m^2，行主序 3×3。 |
| <code>relative_limit</code> | <code>float</code> | 质量和六个惯量分量的相对扰动上界，范围 (0, 0.5]。 |

<a id="massconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False)
```

实现位置：`models/fr_quad/src/fr_quad/components/mass.py:22`

<a id="massconfig-mass"></a>

#### `mass`

```python
mass: float = 1.612868879
```

实现位置：`models/fr_quad/src/fr_quad/components/mass.py:23`

<a id="massconfig-inertia"></a>

#### `inertia`

```python
inertia: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]] = ((0.00937366, -0.00011772, 7.083e-05), (-0.00011772, 0.01175506, -0.00011032), (7.083e-05, -0.00011032, 0.01753355))
```

实现位置：`models/fr_quad/src/fr_quad/components/mass.py:24`

<a id="massconfig-relative_limit"></a>

#### `relative_limit`

```python
relative_limit: float = 0.5
```

实现位置：`models/fr_quad/src/fr_quad/components/mass.py:33`

<a id="massconfig-validate_inertia"></a>

#### `validate_inertia`

```python
def validate_inertia() -> MassConfig
```

拒绝非对称或非正定惯量。

**返回**

| 类型                    | 说明                     |
| ----------------------- | ------------------------ |
| <code>MassConfig</code> | 通过局部物理校验的配置。 |

**异常**

| 类型                    | 说明                         |
| ----------------------- | ---------------------------- |
| <code>ValueError</code> | 惯量非有限、非对称或非正定。 |

实现位置：`models/fr_quad/src/fr_quad/components/mass.py:35`

实现位置：`models/fr_quad/src/fr_quad/components/mass.py:12`

<a id="massproperties"></a>

### `MassProperties`

```python
def MassProperties(cfg: MassConfig) -> None
```

按相对扰动缩放标称质量与惯量，并给出解析逆张量。

六个惯量扰动对应 FRD 对称张量的独立分量；镜像的非对角项共享同一个扰动，从而保持对称性。该块假定配置的不确定度上界足够小，使缩放后的张量仍正定。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>MassConfig</code> | <code>—</code> | 局部质量配置，提供标称质量、惯量与扰动上界。 |

> [!NOTE]
>
> 运行时参数：`mass_unc` 为 `(1,)` 无量纲相对质量扰动，`inertia_unc` 为 `(6,)` 相对惯量扰动 `[xx, yy, zz, xy, xz, yz]`，两者都裁剪到 `±relative_limit`（默认 0.5）。
>
> 输出端口：`mass` 为 `(1,)` 不确定质量（kg）；`inertia` 为 `(3, 3)` 不确定对称惯量矩阵（kg*m^2）；`inertia_inv` 为 `(3, 3)` 逆惯量矩阵（1/(kg*m^2)）。

实现位置：`models/fr_quad/src/fr_quad/components/mass.py:55`
