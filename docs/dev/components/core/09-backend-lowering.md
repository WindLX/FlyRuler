# Backend lowering 与目标分派

本章沿着 `Backend` 的生成协议追踪表达式如何成为可调用 Python、native 扩展或可交付工程，并说明能力检查和缓存身份的边界；用户侧目标选择见[代码生成教程](../../../guide/components/core/05-codegen.md)。

## 源码阅读表

| 源码（相对 `packages/fly_ruler`） | 阅读重点 |
| --- | --- |
| `python/fly_ruler_core/backend_spec.py`、`backends.py`、`targets.py` | `BackendGenerator`、`RuntimeOps`、`Backend` 的配对关系与 target 类型 |
| `python/fly_ruler_core/compiler/compiler.py` | `Compiler.compile` 与 `convert` 对目标的穷举分派 |
| `python/fly_ruler_core/codegen/capabilities.py` | 表达式 operation 能力矩阵与按活根验证 |
| `python/fly_ruler_core/codegen/python/generator.py`、`numpy_lowering.py`、`casadi_lowering.py` | 计划调度与表达式方言转换的分界 |
| `python/fly_ruler_core/codegen/casadi/builder.py`、`functions.py`、`native.py`、`project.py` | CasADi 函数、native 构建、C++ 与 PX4 工程生成 |
| `python/fly_ruler_core/codegen/python/templates/`、`codegen/casadi/templates/` | 生成模块、CMake、Python wrapper、PX4 文件的实际产物形状 |
| `python/fly_ruler_core/artifacts/store.py` | system、plan、program 键及发布依赖 |

## 调用链：计划到目标

```mermaid
flowchart LR
  A[SystemIR] --> B[Compiler.compile]
  B --> C[Rust CompiledPlan]
  C --> D{target}
  D -->|PythonTarget / TorchTarget| E[能力检查与 lowering]
  E --> F[BackendProgram]
  D -->|NativeTarget / NativeBatchTarget| G[CasADi 函数]
  G --> H[生成 C + wrapper + CMake]
  D -->|CppTarget / Px4Target| I[CasADi 工程模板]
```

`Backend` 把惰性 `codegen_factory` 和 `runtime_factory` 绑在同一名称下：前者解释 plan 表达式，后者为 `VariableView` 提供构造、reshape、切片、拼接和显式 `to_numpy`。这样生成器输出的数组方言与运行时打包规则不会错配；缺少可选依赖时的 `MissingBackend` 会报安装错误，不自动改用其他数组库。

`Compiler.compile` 先按目标类型进入 Python、Torch、native 标量、native batch 或工程导出分支。Python target 用其 `Backend` 生成并恢复运行模块；内置 `targets.numpy/jax/casadi` 是内置后端的简写目标。`TorchTarget(device, dtype)` 走同一条 Rust 计划与 Python 生成器，只是把表达式 lower 成 eager 的 `torch` 方言：设备与精度作为模块级常量写进生成源码并进入 program 内容键，因此同一进程可以同时持有 CPU/float32 与 CUDA/float64 的模型，加载产物时 device/dtype 必须与保存时一致。生成器额外导出无零时长分支的 `_flow_nonzero` 函数，供批量视图按样本映射。Native 路径以 CasADi 函数为共同中间层，随后导出 C 并构建 Python 扩展；`CppTarget` 和 `Px4Target` 则生成工程文件，不返回可直接调用的 `CompiledModel`。`Compiler.convert` 接受 CasADi 模型转为 native 目标，复用其计划和函数语义，因此无需重新声明系统。

## Lowering 前的能力契约

`validate_backend_capabilities` 在渲染前确认操作在所选方言中有经过声明的语义。它维护显式 operation 集合及按 backend 列出的不支持原因；遇到 Rust 新增而尚未登记能力语义的 operation 同样失败，避免误把缺少语义当作漏写某个 NumPy/CasADi 调用。错误带 backend、operation、模型路径和原因，便于从表达式根定位。

启用 `prune_unused` 时，generator 汇集连续和约束切片的活根，只 lower 实际被这些入口访问的表达式、Jacobian 查询和资源；关闭时按完整 plan 验证和生成。能力检查和代码裁切使用同一根集合，故死分支上不支持的算子不会阻断裁切构建，活分支仍会失败。NumPy 没有系统级 Jacobian 自动微分支持；CasADi 的 SX 对若干索引、round、stop-gradient 等操作也有明确限制，详见 `capabilities.py`，不要依据 API 名称猜测语义。Torch 后端支持 Jacobian 查询，生成的 Jacobian 表达式保持可微，外层还能继续用 `torch.func.jacrev` 或 `torch.autograd.grad` 叠加求导。

## 方言 lowering 与结构生成

Python generator 负责变量解包、block phase 调度、系统函数、积分入口及模板上下文；表达式 lowering 负责把单个计划节点拼为 `np`、`jnp` 或 `ca` 表达式。结构问题（块次序、布局、入口根）应查 generator 和模板；算子值及导数语义应查对应 lowering 和能力矩阵。模板生成的模块同时携带资源初始化、向量 pack/unpack 和连续/离散/约束函数。

CasADi builder 从同一计划构造 continuous、constrain、discrete、flow 函数。Native 生成器把这些函数写入 `combined.c`，创建 `model_info.json`、pybind11 `wrapper.cpp` 和 `CMakeLists.txt`，然后编译成由 `native_module_name` 确定名称的扩展。batch target 把固定 `batch_size`、线程数与构建类型注入 wrapper 和工程参数。独立 C++ target 走 `codegen/casadi/project.py` 的 CMake 工程模板；PX4 target 走 module 模板并采用 PX4 外部模块布局，这两者的构建入口与依赖不同于 Python runtime。

## 多线性资源的导数图

CasADi 的 `linear` 资源在 `codegen/casadi/resources.py` 构图，Python 模板只传入网格和各输出通道的 Fortran 序列。SX 函数、MX 视图及 native/C++ 生成共享该图。各轴的一维线性插值把物理坐标 $z_j$ 映射到分数节点坐标 $q_j$：内部节点恰好映射到整数，表外继续线性外推。选择下胞索引 $i_j=\min(\max(\lfloor q_j\rfloor,0),N_j-2)$，令 $s_j=q_j-i_j$，胞内表达式为：

$$
F(z)=\sum_{\epsilon\in\{0,1\}^n}V_{i+\epsilon}\prod_{j=1}^n s_j^{\epsilon_j}(1-s_j)^{1-\epsilon_j}.
$$

索引选择的 AD 为零，坐标的一维插值在开胞内的二阶导数也确实为零。跨轴混合导数由显式权重乘积产生。不要把整张多维表替换回默认 `linear` 插值器再依赖其高阶 AD：一阶值正确不能推出导数图可继续求导。

构图时把每个胞的角点和全部输出通道组织成常量向量。运行时在整数胞索引处一次读取角点，再计算权重；这个读取函数只选择常量，不承担连续坐标插值。内部节点使用右胞，最外侧节点及表外使用端胞。所选胞的导数不是跨节点的光滑导数。

显式权重图的规模与 $2^n$ 和输出通道数相关，不随胞数展开；常量角点存储需要 $2^n\prod_j(N_j-1)$ 个节点向量，单胞表为满足读取器的两节点合同再存一份。相较原表，这增加常量存储，换取一次向量读取和完整的胞内导数。修改这个构图模块必须纳入 program 指纹；旧序列化函数保留原图，修复后需要重新编译声明。

NumPy、JAX 和 PyTorch 在各自模板中按角点权重求值。JAX 与 PyTorch 保留胞内混合导数；native 执行生成的数值与导数图，没有独立的运行期 AD 接口。一致性回归应覆盖表值、第一阶控制效能、外层混合 AD、节点单侧、外推与生成 C 的导数求值。

## 张量积 C² cubic 表示

后端无关的 `codegen/resources.py` 负责节点/输出布局校验与 payload 装配，在资源声明时用 SciPy `make_interp_spline(..., k=3, bc_type="not-a-knot")` 逐轴解带状插值系统。令一维配点矩阵 $A_d[j,i]=B_{i,3}(x_{d,j})$，各轴依次解 $A_d c=y$，等价于张量积系统但不显式构造 Kronecker 矩阵。输出通道作为右端的尾部轴保留，系数张量与原表具有相同形状。

$$
S(z)=\sum_{i_1,\ldots,i_D}c_{i_1\ldots i_D}\prod_{d=1}^D B_{i_d,3}(z_d).
$$

一轴的 clamped knot 向量为 $[x_0,x_0,x_0,x_0,x_2,\ldots,x_{n-3},x_{n-1},x_{n-1},x_{n-1},x_{n-1}]$；四节点时只保留两端各四次。原网格点与样条结点是不同概念：not-a-knot 省去 $x_1,x_{n-2}$ 处的拼接。这些原网格面仍可作为连续性检查位置。

每个非退化 knot span 只有四个活跃基函数。准备阶段用 BasisFuns 的多项式递推产生这四个基函数在局部坐标 $u=(z-\ell)/h$ 下的升幂系数，每轴每 span 保存 $4\times4$ 个数；不展开每个多维胞的 $4^D$ 个幂系数。运行时读取 $4^D$ 个局部系数向量，以 Horner 计算基函数，再沿各轴收缩。存储规模为 $O(M\prod_d n_d+16\sum_d n_d)$，求值算术规模与 $M4^D$ 相关，定位使用各轴跨度边界。

$$
B_{i,p}(z)=\frac{z-t_i}{t_{i+p}-t_i}B_{i,p-1}(z)+\frac{t_{i+p+1}-z}{t_{i+p+1}-t_{i+1}}B_{i+1,p-1}(z).
$$

每个内部 knot 为单结点，三次 B-spline 具有 C² 拼接；张量积的同轴二阶及跨轴混合导数由同一表达式产生。局部索引的导数为零不意味着基函数权重的导数为零，局部坐标的 $1/h$ 因子必须保留。表外仅选择首末 span，仍以原查询坐标计算 $u$，从而延拓首末多项式；没有 query clip、零值或零导数支路。

CasADi 使用同一系数的 Fortran 网格顺序和通道交错读取，显式 `map` 一批局部系数读取，保留内部 MX 函数，以 `never_inline=True` 支持 SX/MX 调用。查询坐标维度远小于常量系数数目，`ad_weight=0` 选择 forward AD；函数边界使 MX AD 先消除整数索引的零种子，再生成数值导数。提前展开为 SX 会为每个系数读取保留零方向的 forward 调用，高阶 AD 又复制这些读取，形成额外图规模与运行成本。保留 MX 并不改变多项式或引入独立拟合的导数表，生成 C 仍包含全部依赖，无运行期 CasADi 插件需求。

整数读取保留默认 AD 设置。CasADi 3.8.1 的 `is_diff_in=False` 和 `stop_diff(..., 1)` 在 SX 嵌套 AD 探针下会产生 NaN；这里不使用这些选项或 `custom_jacobian`。模板传入持久化系数，不调用独立 bspline 拟合插件，其默认表外零值不符合端片延拓合同。Torch 用逐轴乘加归约。

JAX 的 `codegen/jax/resources.py` adapter 封装局部读取、基函数与求导，模板仅传入统一 payload；其他后端不导入 JAX。`dynamic_slice` 连续读取形状为 `(4, ..., 4, M)` 的局部块，各轴 start 已由 span 选择限制在 `[0,n_d-4]`，因此切片操作的自身边界限制不会裁切查询坐标或改变端片延拓。普通 `jacfwd` 会沿 tangent 维度传播张量，解析 `custom_jvp` 则复用已收缩的末轴前缀，分别用一轴的导数权重替换原权重形成梯度列，最后与坐标方向相乘：

$$
\frac{dB}{dz}=\frac{(3p_3u+2p_2)u+p_1}{h},\qquad
\dot S=\sum_d\left(\partial_d S\right)\dot z_d.
$$

该 JVP 是可微多项式表达式，不停止梯度、不保存独立导数表，也没有固定求导阶数。外层 JVP/VJP 与 Hessian 继续对这些表达式求导；公开系统回归覆盖混合项、节点两侧和表外。值、偏导收缩和最终方向乘法均使用 `precision=HIGHEST`，它不把 FP32 运算变成 FP64，也不保证与另一归约顺序逐位相同。

系数、跨度边界和基函数通过原有 payload/assets 机制保存，恢复时不重新拟合。program 指纹包含准备模块和构图模块，native 指纹扫描真实 codegen 目录。加载不设置独立的 cubic 语义版本拒绝策略：不兼容字段或形状在消费路径自然报错；旧保存源码或函数也可能继续执行。新数学实现需从声明重新编译，直接加载旧产物不保证采用当前实现。

构造和边界定义参考 [SciPy make_interp_spline](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.make_interp_spline.html) 与 [BSpline](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.BSpline.html)；dot 精度参考 [JAX precision](https://docs.jax.dev/en/latest/201/precision.html)，求导组合参考 [JAX custom_jvp](https://docs.jax.dev/en/latest/_autosummary/jax.custom_jvp.html)。

## 贯穿例子：同一模型的三个交付形态

假设 plan 中有状态 `Root.airframe::position`、动力学导数和输出 `Root.airframe::speed`。以 `PythonTarget(fr.backends.jax)` 编译时，能力矩阵先审核活根，再由 NumPy-like lowerer 选择 `jnp` 拼算子，结构模板输出 Python 模块并由 JAX runtime 承载函数。以 `NativeBatchTarget(batch_size=8)` 编译时，CasADi 根据该 plan 建立函数，再生成 batch wrapper；运行调用接受 `(8, D)` 向量。以 `CppTarget(project_name="flight_model")` 导出时，CasADi project 渲染独立工程文件，工程名只影响导出项目的命名，不把它变成 Python Backend。

## 关键结构与不变量

- `Backend` 的 generator 和 runtime 必须成对；backend 名是 artifact program 身份字段。
- 能力矩阵是显式审核表，新 operation 未登记时 fail closed；方言差异要记录真实数值/导数语义。
- `prune_unused` 同时约束 lowering、资源收集和能力校验；它不等价于第三方编译器优化。
- Native 的 batch 大小属于目标 ABI；C++/PX4 是工程导出目标，不是 Python runtime 后端。
- 自定义 backend 的标识策略需由调用者负责：内置 program key 对已知 lowering 文件做指纹，对未知名称的库标识写为 `custom`；这不等于任意自定义实现源码会自动进入内容键。

## 修改影响与窄回归

新增表达式 operation，要同步 Rust 表达式注册、NumPy/JAX 与 CasADi lowering、能力表和对应测试；新增 target 分支，要同步 compiler 分派、provenance、artifact 键/元数据及导出模板。改变模板或 lower 语义会影响 program 缓存身份；改变 C++/PX4 模板还要验证相应工程产物。

| 变更 | 最窄回归命令 |
| --- | --- |
| Python lowerer、generator 或模板 | `cd packages/fly_ruler && just test-python-one tests/core/codegen` |
| compiler 目标、缓存键或归档流程 | `cd packages/fly_ruler && just test-python-one tests/core/test_compiler_targets.py` |
| Rust plan/operation 或 native FFI | `cd packages/fly_ruler && just _test-rust` |

新增目标后还需运行包级 `just check` 和 `just test`，覆盖类型检查、Rust 与下游教学示例。

## 相关页面

- [编译与计划](../core/03-compile-plan.md)：lowering 的输入 plan 从何而来
- [后端与代码生成](../core/04-backends-codegen.md)：后端入口和扩展清单
- [运行时 ABI](10-runtime-abi.md)：生成函数的数组输入输出约定
- [产物生命周期](11-artifact-lifecycle.md)：生成物如何寻址和加载
- [代码生成教程](../../../guide/components/core/05-codegen.md)：用户侧目标选择与导出
