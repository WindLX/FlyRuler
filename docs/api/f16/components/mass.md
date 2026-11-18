# fr_f16.components.mass

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 标称质量、惯量与有界相对扰动。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`F16MassConfig`](#f16massconfig) | 类   | 本页     |
| [`F16Mass`](#f16mass)             | 函数 | 本页     |

## 定义

<a id="f16massconfig"></a>

### `F16MassConfig`

```python
class F16MassConfig(BaseModel)
```

标称质量、FRD 重心惯量与局部相对扰动上界。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>model_config</code> | — | 冻结局部结构并拒绝未知字段的 Pydantic 校验策略。 |
| <code>mass</code> | <code>float</code> | 标称质量，kg，有限正数。 |
| <code>inertia</code> | <code>tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]</code> | 对称正定惯量张量，kg*m^2，行主序 3×3。 |
| <code>relative_limit</code> | <code>float</code> | 质量和六个惯量分量的相对扰动上界，范围 (0, 0.5]。 |

<a id="f16massconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False)
```

实现位置：`models/fr_f16/src/fr_f16/components/mass.py:23`

<a id="f16massconfig-mass"></a>

#### `mass`

```python
mass: float = Mass.slug_to_kg(636.94)
```

实现位置：`models/fr_f16/src/fr_f16/components/mass.py:24`

<a id="f16massconfig-inertia"></a>

#### `inertia`

```python
inertia: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]] = ((Inertia.slug_ft2_to_kg_m2(9496.0), 0.0, -Inertia.slug_ft2_to_kg_m2(982.0)), (0.0, Inertia.slug_ft2_to_kg_m2(55814.0), 0.0), (-Inertia.slug_ft2_to_kg_m2(982.0), 0.0, Inertia.slug_ft2_to_kg_m2(63100.0)))
```

实现位置：`models/fr_f16/src/fr_f16/components/mass.py:25`

<a id="f16massconfig-relative_limit"></a>

#### `relative_limit`

```python
relative_limit: float = 0.5
```

实现位置：`models/fr_f16/src/fr_f16/components/mass.py:38`

<a id="f16massconfig-validate_inertia"></a>

#### `validate_inertia`

```python
def validate_inertia() -> F16MassConfig
```

拒绝非对称或非正定惯量。

**返回**

| 类型                       | 说明                     |
| -------------------------- | ------------------------ |
| <code>F16MassConfig</code> | 通过局部物理校验的配置。 |

**异常**

| 类型                    | 说明                         |
| ----------------------- | ---------------------------- |
| <code>ValueError</code> | 惯量非有限、非对称或非正定。 |

实现位置：`models/fr_f16/src/fr_f16/components/mass.py:40`

实现位置：`models/fr_f16/src/fr_f16/components/mass.py:13`

<a id="f16mass"></a>

### `F16Mass`

```python
def F16Mass(cfg: F16MassConfig) -> None
```

对质量和对称惯量施加有界相对不确定度。

`inertia_unc` 顺序为 `[xx, yy, zz, xy, xz, yz]`；镜像分量共享同一扰动，因此 FRD 惯量张量保持对称。假定配置上界使张量保持正定。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16MassConfig</code> | <code>—</code> | F-16 配置，提供标称惯量与相对不确定度上界。 |

实现位置：`models/fr_f16/src/fr_f16/components/mass.py:60`
