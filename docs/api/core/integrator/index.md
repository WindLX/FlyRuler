# fly_ruler_core.integrator

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler 积分器包。

只保留 Butcher 表：代码生成会直接把表内联进产物。运行期积分器类已经移除，其职责由 `_emit_discrete_fn` 中生成积分循环取代。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`ButcherTableau`](tableau.md#butchertableau) | 类 | [fly_ruler_core.integrator.tableau](tableau.md) |
| [`get_tableau`](tableau.md#get_tableau) | 函数 | [fly_ruler_core.integrator.tableau](tableau.md) |
