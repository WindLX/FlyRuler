# 编译器

`Compiler` 只接受 `SystemIR`。它不是 JAX/CasADi 的替代品，而是 FlyRuler 的
领域编译器：负责组件语义、拓扑、执行顺序、向量布局、effects monitor 和
仿真步进契约；数值表达式最终委托 `MathBackend`。

## CompilerSpec

```python
spec = fr.CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)
model = fr.Compiler(spec).compile(system_ir)
```

| 字段 | 说明 |
| --- | --- |
| `integrator_cls` | 积分器类 |
| `dt` | 仿真步长 |

## 编译流程

```text
SystemIR
  -> TopologyMaterializer
  -> PyTopology (Rust FFI)
  -> PyCompiler.analyze()
  -> routing / schedule / layout / execution_plan
  -> IR evaluator + integrator
  -> CompiledModel
```

`TopologyMaterializer` 是 Python 侧唯一直接调用 `PyTopology.add_block`、
`add_input`、`add_output`、`connect` 的模块。这里的 Rust block 是 topology
execution node，不是用户继承的 Python 类。

## 运行时执行

`continuous_fn(t, x, xd, u, p)` 使用两阶段执行：

1. 注入系统输入。
2. 恢复所有 state-dependent outputs。
3. 按 Rust schedule 计算 input-dependent outputs。
4. 直接对 `BlockIR` 求值，得到 dynamics、next_step、effects。
5. 按 layout 拼接 `x_dot`、`xd_next`、`y`、`monitor`。

`discrete_fn` 将 `continuous_fn` 包装为积分器需要的 ODE，积分后执行
`fr.constrain(...)` 声明的状态约束，再返回当前步输出和 monitor。

## CompiledModel

| 属性 / 方法 | 说明 |
| --- | --- |
| `backend` / `dt` | 编译后端与步长 |
| `layout` / `execution_plan` / `routing` | Rust 分析结果 |
| `component_map` | `BlockId -> BlockIR` |
| `param_defaults` | 参数路径到默认值 |
| `x`, `xdot`, `xd`, `u`, `p`, `y` | 变量空间 |
| `build_x/build_xd/build_u/build_p` | 构建扁平向量 |
| `get_x/get_y/get_monitor` | 读取扁平向量 |

## 参数默认值

`fr.param(default=...)` 的默认值保存在 `CompiledModel.param_defaults` 中。
`model.p.build({})` 会自动使用默认值；没有默认值的参数补零。默认值不改变
Rust layout，只影响参数向量构建和 probe tracing。

## 设计边界

FlyRuler compiler 不实现 AD、JIT、通用 array frontend 或优化器。它只编译
系统建模 IR；数值能力由 NumPy/CasADi/JAX 后端提供。
