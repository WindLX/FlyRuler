# fr_f16.blocks.lef

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

以 SI 输入、弧度状态实现的前缘襟翼动力学。

## 公开成员

| 名称                                  | 类型 | 定义位置 |
| ------------------------------------- | ---- | -------- |
| [`LeadingEdgeFlap`](#leadingedgeflap) | 函数 | 本页     |

## 定义

<a id="leadingedgeflap"></a>

### `LeadingEdgeFlap`

```python
def LeadingEdgeFlap(cfg: F16Config) -> None
```

复现 pyf16 的前缘襟翼反馈与作动动力学。

对外空气数据输入是 SI/弧度，但经验反馈律使用度和原始的动压/静压比值。存储的 LEF 状态保持弧度，`feedback_state` 保持度，以免改变源律的数值状态定义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16Config</code> | <code>—</code> | F-16 配置，提供大气模型选择。 |

实现位置：`models/fr_f16/src/fr_f16/blocks/lef.py:35`
