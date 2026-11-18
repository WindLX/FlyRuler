# fr_f16.components.lef

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

以 SI 输入、弧度状态实现的前缘襟翼动力学。

## 公开成员

| 名称                                  | 类型 | 定义位置 |
| ------------------------------------- | ---- | -------- |
| [`F16LEFConfig`](#f16lefconfig)       | 类   | 本页     |
| [`LeadingEdgeFlap`](#leadingedgeflap) | 函数 | 本页     |

## 定义

<a id="f16lefconfig"></a>

### `F16LEFConfig`

```python
class F16LEFConfig(BaseModel)
```

前缘襟翼经验调度所用的大气口径。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>atmosphere</code> | <code>F16AtmosphereModel</code> | pyf16 或 atmos76，与气动模块使用同一口径。 |

<a id="f16lefconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid')
```

冻结调度配置并拒绝未知字段。

实现位置：`models/fr_f16/src/fr_f16/components/lef.py:21`

<a id="f16lefconfig-atmosphere"></a>

#### `atmosphere`

```python
atmosphere: F16AtmosphereModel = 'pyf16'
```

实现位置：`models/fr_f16/src/fr_f16/components/lef.py:23`

实现位置：`models/fr_f16/src/fr_f16/components/lef.py:14`

<a id="leadingedgeflap"></a>

### `LeadingEdgeFlap`

```python
def LeadingEdgeFlap(cfg: F16LEFConfig) -> None
```

复现 pyf16 的前缘襟翼反馈与作动动力学。

对外空气数据输入是 SI/弧度，但经验反馈律使用度和原始的动压/静压比值。存储的 LEF 状态保持弧度，`feedback_state` 保持度，以免改变源律的数值状态定义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16LEFConfig</code> | <code>—</code> | F-16 配置，提供大气模型选择。 |

实现位置：`models/fr_f16/src/fr_f16/components/lef.py:26`
