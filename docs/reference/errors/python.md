---
prev: false
next: false
---

# Python 错误码

以下两类核心异常携带稳定的 `code` 属性，可在代码中按异常类型精确捕获并读取结构化定位字段。完整复现脚本见 `packages/fly_ruler/examples/core/error_contracts.py`。

## 目标不支持算子语义 {#目标不支持算子语义}

- **错误码**：`flyruler.codegen.backend_capability`
- **异常类**：`fly_ruler_core.codegen.BackendCapabilityError`
- **常用属性**：`code`、`backend`、`operation`、`path`、`reason`

当合法模型中的某个内建算子无法在所选目标后端保持原语义时（例如 CasADi SX 路径不支持 `stop_gradient`），目标生成阶段会抛出此异常。根据 `operation` 与 `backend` 改用支持的后端（如 NumPy / JAX），或改写对应表达式。

将下面导入与片段存为 `capability_error.py`，在末尾调用 `_capability()` 即可复现错误与修复过程：

```python
import numpy as np
import fly_ruler_core as fr
from fly_ruler_core import compiler, runtime, targets
from fly_ruler_core.codegen import BackendCapabilityError
```

<<< @/../packages/fly_ruler/examples/core/error_contracts.py#capability

预期先打印带 `operation=stop_gradient` 与 `path=Root.plant::y` 的错误，随后切换到 NumPy 目标并输出 `[2.0]`。

::: tip 不要仅凭前向值相同忽略梯度语义若模型依赖 `stop_gradient` 或 `ste` 的梯度阻断语义，请直接选择支持该语义的目标后端，避免仅为了编译通过而删掉算子。:::

- 相关入口：[异常 API](/api/core/codegen/#backendcapabilityerror) · [三个后端对比](/guide/concepts/compilation#三个后端) · 源码：`packages/fly_ruler/python/fly_ruler_core/codegen/errors.py`

## 用户算子契约不满足 {#用户算子契约不满足}

- **错误码**：`flyruler.operator.contract`
- **异常类**：`fly_ruler_core.model.operators.OperatorError`
- **常用属性**：`code`、`operator_id`、`path`、`backend`、`capability`

模型声明可以独立保存 `fr.math.call` 的数学契约；当编译或从 Python 源码产物恢复模型时，当前进程必须注册匹配的定义、语义版本、后端实现与修订号（`revision`），否则触发此异常。

将下面导入与片段存为 `operator_error.py`，在末尾调用 `_operator()` 即可观察缺失提供者报错与注册后恢复：

```python
import numpy as np
import fly_ruler_core as fr
from fly_ruler_core import compiler, operators, runtime, targets
from fly_ruler_core.model.operators import OperatorDefinition, OperatorError, TensorSpec
```

<<< @/../packages/fly_ruler/examples/core/error_contracts.py#operator

预期先捕获 `capability=definition` 的异常，调用 `operators.register(...)` 后正常输出 `[2.0]`。

::: tip 进程内注册状态 `operators.register(...)` 作用于当前 Python 进程全局注册表；重复复现“未注册失败”场景时，请重启新的 Python 进程。算子保存与恢复规则见[接入自定义算子](/guide/modeling/operators)。:::

- 相关入口：[OperatorError API](/api/core/model/operators#operatorerror) · [register API](/api/core/operators/#register) · 源码：`packages/fly_ruler/python/fly_ruler_core/model/operators.py`

## 运行整组契约示例

```bash
python packages/fly_ruler/examples/core/error_contracts.py
```

脚本会依次触发并修复连接维度、目标能力与算子提供者三类错误。

返回[按现象查错](/reference/errors/) · 继续查看[模型检查诊断](/reference/errors/model-checks)
