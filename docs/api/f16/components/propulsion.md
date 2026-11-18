# fr_f16.components.propulsion

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 轴向推力与局部扰动配置。

## 公开成员

| 名称                                          | 类型 | 定义位置 |
| --------------------------------------------- | ---- | -------- |
| [`F16PropulsionConfig`](#f16propulsionconfig) | 类   | 本页     |
| [`F16Propulsion`](#f16propulsion)             | 函数 | 本页     |

## 定义

<a id="f16propulsionconfig"></a>

### `F16PropulsionConfig`

```python
class F16PropulsionConfig(BaseModel)
```

轴向推力载荷的相对扰动上界。

每个不确定度 `delta` 都以 `1 + delta` 缩放标称量，编译后的模型把输入对称裁剪到 `relative_limit`。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>relative_limit</code> | <code>float</code> | 相对扰动上界，取值范围 0~0.5 且须为正。 |

<a id="f16propulsionconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False)
```

冻结推力参数并拒绝未知字段。

实现位置：`models/fr_f16/src/fr_f16/components/propulsion.py:19`

<a id="f16propulsionconfig-relative_limit"></a>

#### `relative_limit`

```python
relative_limit: float = 0.5
```

实现位置：`models/fr_f16/src/fr_f16/components/propulsion.py:22`

实现位置：`models/fr_f16/src/fr_f16/components/propulsion.py:9`

<a id="f16propulsion"></a>

### `F16Propulsion`

```python
def F16Propulsion(cfg: F16PropulsionConfig) -> None
```

把执行机构推力转换为 FRD +X 方向力。

pyf16 植物直接给出推力而不建模发动机转子动力学，因此 `thrust_unc` 表示执行机构状态下游的有界相对推力误差。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16PropulsionConfig</code> | <code>—</code> | 不确定度配置，提供相对扰动上界。 |

实现位置：`models/fr_f16/src/fr_f16/components/propulsion.py:25`
