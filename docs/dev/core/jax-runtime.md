# JAX Runtime

JAX 的 platform、allocator 和 GPU 预分配在第一次导入/初始化时确定。FlyRuler 提供进程级启动配置，但不会把这些选项放进 `CompilerSpec`：它们控制 JAX runtime，而不是模型 IR、积分器或 backend source。

## 安装

```bash
uv add "fly-ruler-core[jax]"          # 跨平台 CPU JAX
uv add "fly-ruler-core[jax-cuda12]"   # 显式 CUDA 12
uv add "fly-ruler-core[jax-cuda13]"   # 显式 CUDA 13
```

`fly-ruler-core[all]` 只包含 CPU JAX 与 CasADi，不会隐式安装 CUDA wheel。

## 启动配置

配置必须发生在任何 `import jax` 之前：

```python
import fly_ruler_core as fr

fr.configure_jax_runtime(
    fr.JaxRuntimePolicy(
        platforms=("cpu",),
        preallocate=False,
        memory_fraction=None,
        allocator=None,
        enable_x64=True,
    )
)

import jax
```

该 API 只设置用户显式提供的进程环境项，不导入 JAX。JAX 已经出现在 `sys.modules` 时调用会立即失败，避免“配置返回成功但实际上未生效”。常规 core、RL 与 aircraft model 测试固定 CPU、关闭预分配并启用 x64；GPU 训练由 launcher 明确选择 extra 和 policy。

## 数组 ownership

JAX backend 返回 immutable backend-native array。`np.asarray(jax_array)` 可能得到只读零拷贝 view，因此不能假设可以调用 `fill()` 或原位 reset。需要可写 host state 时显式复制：

```python
import jax
import numpy as np

writable = np.array(jax.device_get(value), copy=True)
```

纯 JAX loop 应重新构建 state 或使用 functional update，不把 JAX 返回值当作可写 NumPy buffer。

## 推荐执行路径

| 场景 | 推荐路径 |
|---|---|
| 小控制器、单步审计、普通单线程 loop | NumPy eager |
| 单条高频大型 aircraft trajectory | CasADi → native |
| 批量 rollout、学习与大量并行环境 | JAX + 外层 `jax.jit/vmap/scan` |

FlyRuler 不自动 JIT 单次 `continuous_fn`，也不跨 plant/controller 融合 loop。很小的 eager JAX controller 每步被 Python 调用时，dispatch 成本可能高于其数学计算；这不是 native plant codegen 的性能问题。

## 常见错误

### GPU OOM 出现在很小的模型

JAX 默认 GPU allocator 可能预分配大部分显存。单元测试和审计工具应在 import 前选择 CPU 或关闭预分配；不要让桌面 GPU 的当前剩余显存决定测试能否启动。

### Reset 报只读数组

这是 NumPy view ownership 问题。使用显式 host copy，或保持 JAX functional state，不对 `np.asarray(jax_array)` 原位修改。

### JAX 单轨迹比 native 慢

检查是否在 Python loop 中反复调用未 JIT 的小 JAX graph。单轨迹 plant/controller 可分别使用 native/NumPy；需要 JAX 时把完整 rollout 放进 `jit`/`scan`，而不是只 JIT 一个极小 step 后仍在 Python 中调度。
