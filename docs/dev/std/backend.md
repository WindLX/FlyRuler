# 后端抽象

FlyRuler 通过 `MathBackend` 泛型接口支持三种数学后端，实现同一套 Block 代码在不同计算后端上运行。

## 三种后端

| 后端            | 适合场景                       | 底层库        | 依赖类型 |
| --------------- | ------------------------------ | ------------- | -------- |
| `NumpyBackend`  | 常规数值仿真、单元测试         | NumPy + SciPy | 必需     |
| `CasADiBackend` | 配平优化、符号求导、自动微分   | CasADi SX/MX  | 必需     |
| `JAXBackend`    | 大批量仿真、GPU 加速、自动微分 | JAX + CUDA 12 | **可选** |

::: tip JAX 是可选依赖
`JAXBackend` 不会随 `fly-ruler-std` 默认安装。如需使用，请显式安装：

```bash
uv add "fly-ruler-std[jax]"
```

未安装 JAX 时，`from fly_ruler_std.backends import JAXBackend` 会返回 `None`，`NumpyBackend` 与 `CasADiBackend` 不受影响。
:::

## `MathBackend` 接口

后端必须提供的基础操作：

```python
class MathBackend(Generic[Symbol]):
    # 构造
    def scalar(value: float) -> Symbol
    def ones(shape) -> Symbol
    def zeros(shape) -> Symbol
    def matrix(data) -> Symbol

    # 算术
    def add(a, b) -> Symbol
    def sub(a, b) -> Symbol
    def mul(a, b) -> Symbol
    def div(a, b) -> Symbol
    def matmul(a, b) -> Symbol

    # 数学函数
    def sin(x) -> Symbol
    def cos(x) -> Symbol
    def exp(x) -> Symbol
    def sqrt(x) -> Symbol
    def clip(x, lo, hi) -> Symbol
    # ...

    # 转换
    def asarray(symbol) -> np.ndarray  # Symbol → numpy
```

## 选择指南

| 场景                   | 推荐后端                           |
| ---------------------- | ---------------------------------- |
| 运行仿真、检查时序响应 | `NumpyBackend`                     |
| 寻找配平点、求解稳态   | `CasADiBackend`                    |
| 批量 Monte Carlo       | `JAXBackend`                       |
| 在工作点做线性化       | `CasADiBackend`（TrimSolver 执行） |

## 后端消费方式

```python
system = System(NumpyBackend, name="demo")
# 系统中所有 Block 自动使用指定后端
```

Block 通过 `self.backend` 访问后端，不直接导入具体后端模块。

## 添加新后端

1. 实现 `MathBackend` 接口
2. 在 `blocks/__init__.py` 中注册后端类型
3. 确保所有标准 Block 的 `forward` 方法中使用的后端操作均被实现

## 相关页面

- [标准库架构](/dev/std/)
- [Block 开发](/dev/std/block-dev)
