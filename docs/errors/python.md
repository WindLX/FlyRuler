# Python 稳定错误码

以下两类错误携带稳定 `code`，可按异常类型捕获并读取结构化字段。它们描述的是目标能力或算子契约失败，不代表输入文件损坏或模型状态已经推进。

## 目标不支持算子语义

**`flyruler.codegen.backend_capability` · `BackendCapabilityError`**

合法模型中的某个内建算子无法在所选目标上保持原语义时，目标生成会失败。读取 `backend`、`operation`、`path` 和 `reason`，先确定出错的算子与目标，再选择支持它的目标或重新设计表达式。

例如 CasADi SX 路径不能保持这里的 `stop_gradient` 语义；NumPy 可执行同一模型的前向值。改变目标可以修复这个示例；若应用依赖梯度阻断，还必须选择满足所需自动微分语义的目标，不能仅凭前向值相同就移除该算子。

将下面导入和片段存为 `capability_error.py`，在文件末尾调用 `_capability()`：

```python
import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core import compiler, runtime, targets
from fly_ruler_core.codegen import BackendCapabilityError
```

<<< @/../packages/fly_ruler/examples/core/error_contracts.py#capability

预期先打印带 `operation=stop_gradient` 与 `path=Root.plant::y` 的错误，然后打印修复后的前向值 `[2.0]`。

- [异常 API](../api/core/codegen/index.md#backendcapabilityerror)
- [目标选择](../guide/concepts/compilation.md#三个后端)
- 实现：`packages/fly_ruler/python/fly_ruler_core/codegen/errors.py`；具体失败条件由目标 lowering 决定。

## 用户算子契约不满足

**`flyruler.operator.contract` · `OperatorError`**

数学定义与提供者分开管理。声明可以保存算子契约；生成或恢复需要提供者的目标时，当前进程必须注册匹配的定义、语义版本和后端实现。定义缺失、能力不足、导数阶数不足或实现修订不匹配，都可能产生这个错误。

读取 `operator_id`、`path`、`backend`、`capability` 和异常消息。先核对 ID/语义版本，再检查目标实现、能力和 `revision`；实现变化后更新修订并重新生成相关目标。恢复已编译 native 目标与重新生成 Python 目标的提供者要求不同，见[算子保存与恢复](../guide/components/core/08-operators.md)。

下面示例先省略提供者，再通过公开 `register` 修复。将导入和片段存为 `operator_error.py`，末尾调用 `_operator()`；每次在新 Python 进程中运行：

```python
import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core import compiler, operators, runtime, targets
from fly_ruler_core.model.operators import OperatorDefinition, OperatorError, TensorSpec
```

<<< @/../packages/fly_ruler/examples/core/error_contracts.py#operator

预期先打印 `capability=definition` 的错误，再打印注册后的结果 `[2.0]`。注册是进程内显式动作；重复在同一解释器执行整个失败复现时，先前注册的提供者仍然存在。

- [异常与数学契约 API](../api/core/model/operators.md#operatorerror)
- [注册 API](../api/core/operators/index.md#register)
- 实现：`packages/fly_ruler/python/fly_ruler_core/model/operators.py`、`operators/_registry.py` 与 `operators/_requirements.py`。

## 运行整组示例

在已有仓库的根目录执行 `python packages/fly_ruler/examples/core/error_contracts.py`，可依次触发并修复连接维度、目标能力和算子提供者三个问题。示例中的断言同时校验失败路径和修复后的行为。

返回[错误参照](index.md)，或继续读[模型检查诊断](model-checks.md)。
