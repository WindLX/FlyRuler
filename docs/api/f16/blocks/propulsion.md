# fr_f16.blocks.propulsion

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

带运行时不确定度的简化 F-16 轴向推力载荷。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`F16Propulsion`](#f16propulsion) | 函数 | 本页     |

## 定义

<a id="f16propulsion"></a>

### `F16Propulsion`

```python
def F16Propulsion(cfg: F16UncertaintyConfig) -> None
```

把执行机构推力转换为 FRD +X 方向力。

pyf16 植物直接给出推力而不建模发动机转子动力学，因此 `thrust_unc` 表示执行机构状态下游的有界相对推力误差。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16UncertaintyConfig</code> | <code>—</code> | 不确定度配置，提供相对扰动上界。 |

实现位置：`models/fr_f16/src/fr_f16/blocks/propulsion.py:8`
