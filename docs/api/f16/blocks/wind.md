# fr_f16.blocks.wind

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

由标准 FlyRuler 风块组合而成的 F-16 风子系统。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`F16WindParameters`](#f16windparameters) | 函数 | 本页     |
| [`F16Wind`](#f16wind)                     | 函数 | 本页     |

## 定义

<a id="f16windparameters"></a>

### `F16WindParameters`

```python
def F16WindParameters(cfg: F16Config) -> None
```

暴露运行时风参数，默认值来自编译期配置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16Config</code> | <code>—</code> | F-16 配置，提供风速、风向和湍流强度的默认值。 |

实现位置：`models/fr_f16/src/fr_f16/blocks/wind.py:16`

<a id="f16wind"></a>

### `F16Wind`

```python
def F16Wind(cfg: F16Config) -> None
```

组合剪切修正后的稳态风与带门控的 Dryden 湍流。

Dryden 的空速取机体系速度模长而非风修正后的 TAS，因此风子系统不会通过气动通道形成代数反馈环。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16Config</code> | <code>—</code> | F-16 配置，提供风场与 Dryden 参数。 |

实现位置：`models/fr_f16/src/fr_f16/blocks/wind.py:34`
