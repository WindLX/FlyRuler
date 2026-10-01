# fly_ruler_std.runtime.loop.helpers

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

为离散编译模型构造标准循环任务的辅助函数。

## 公开成员

| 名称                                                    | 类型 | 定义位置 |
| ------------------------------------------------------- | ---- | -------- |
| [`make_discrete_model_task`](#make_discrete_model_task) | 函数 | 本页     |

## 定义

<a id="make_discrete_model_task"></a>

### `make_discrete_model_task`

```python
def make_discrete_model_task(model: Any, *, name: str = 'model', rate_hz: float, x_key: str = 'x', xd_key: str = 'xd', u_key: str = 'u', p_key: str = 'p', y_key: str = 'y', effects_key: str = 'effects', stage: str = 'dynamics', order: int = 0, wait_for: tuple[str, ...] = ()) -> LoopTask
```

构造每次调用推进一次离散模型的循环任务。

回调从 `ctx.state` 按键取出 `x`、`xd`、`u`、`p`，调用 `model.discrete_fn`，再把返回的 `x`、`xd`、`y`、`effects` 写回 `ctx.state`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>Any</code> | <code>—</code> | 提供 <code>discrete_fn</code> 的已编译模型。 |
| <code>name</code> | <code>str</code> | <code>'model'</code> | 任务名称，默认 <code>model</code>。 |
| <code>rate_hz</code> | <code>float</code> | <code>—</code> | 任务执行速率，单位赫兹。 |
| <code>x_key</code> | <code>str</code> | <code>'x'</code> | <code>ctx.state</code> 中连续状态的键，默认 <code>x</code>。 |
| <code>xd_key</code> | <code>str</code> | <code>'xd'</code> | <code>ctx.state</code> 中离散状态的键，默认 <code>xd</code>。 |
| <code>u_key</code> | <code>str</code> | <code>'u'</code> | <code>ctx.state</code> 中输入的键，默认 <code>u</code>。 |
| <code>p_key</code> | <code>str</code> | <code>'p'</code> | <code>ctx.state</code> 中参数的键，默认 <code>p</code>。 |
| <code>y_key</code> | <code>str</code> | <code>'y'</code> | <code>ctx.state</code> 中输出的键，默认 <code>y</code>。 |
| <code>effects_key</code> | <code>str</code> | <code>'effects'</code> | <code>ctx.state</code> 中效果量的键，默认 <code>effects</code>。 |
| <code>stage</code> | <code>str</code> | <code>'dynamics'</code> | 任务所属阶段，默认 <code>dynamics</code>。 |
| <code>order</code> | <code>int</code> | <code>0</code> | 同阶段内的排序键，默认 0。 |
| <code>wait_for</code> | <code>tuple[str, ...]</code> | <code>()</code> | 需要先完成的任务名序列，默认空元组。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>LoopTask</code> | 可用于 <code>SyncLoop</code> 或 <code>AsyncRealtimeLoop</code> 的 <code>LoopTask</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/loop/helpers.py:11`
