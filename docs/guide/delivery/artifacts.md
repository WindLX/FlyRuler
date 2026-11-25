# 保存与导出产物

除了在 Python 中直接运行 NumPy、CasADi 或 JAX 后端，FlyRuler 还可以将同一份模型编译为**本机 native Python 扩展**（支持单实例与固定批量并行），或导出为脱离 Python 独立构建的 **C++ 工程**与 **PX4 模块**。

对应示例：`packages/fly_ruler/examples/core/native.py`、`artifacts.py`、`subnormal.py`。

## 1. 编译本机 native 扩展

使用 `targets.NativeTarget` 将模型编译为本机 C++ 扩展并绑定为 `NativeModel`（调用接口与普通模型一致，输入为宿主 NumPy 数组）：

<<< @/../packages/fly_ruler/examples/core/native.py#05-codegen-1

### 各平台的编译与运行依赖 {#各平台的编译与运行依赖}

native 扩展在当前操作系统上调用本机 C++ 工具链编译（需要 Python 3.12+、CMake 3.20+、支持 C++17 的编译器与构建器；CasADi 与 pybind11 随 `fly-ruler` 依赖自带）。

| 平台 | 本地工具链 | 构建器与补充说明 |
| --- | --- | --- |
| Linux | GCC/G++ 或 Clang + `python3-dev` | Ninja 或 Make；`batch` 多线程需 OpenMP；`embedded` 资源需 GNU `objcopy` |
| Windows x64 | MSVC x64 Build Tools + Windows SDK（从 x64 开发者终端启动） | 推荐 Ninja；`embedded` 资源需支持 `pe-x86-64` 的 GNU `objcopy` |
| macOS | Xcode Command Line Tools (Clang) | Ninja 或 Make；资源模式请使用 `external_npz` |

### CMake 构建设置 {#cmake-构建设置}

::: details CMake 参数与同进程多实例并发说明

可通过 `targets.NativeBuildOptions(cmake_args=...)` 传入自定义生成器或工具链参数（如 `-G Ninja`）。构建失败时可查看 `model.artifact` 目录下的 `configure.log` 与 `build.log`。

#### 在同一进程中运行多个实例

native 产物支持“**实例间并行、实例内串行**”：对同一目标产物多次调用 `runtime.bind(...)` 会创建独立的运行工作区（共享只读资源与扩展代码），`continuous_fn` / `discrete_fn` / `observe_fn` / `constrain_fn` / `flow_fn` 在纯计算区释放 GIL。

<<< @/../packages/fly_ruler/examples/core/native.py#native-concurrency

:::

### Subnormal 浮点执行策略 {#subnormal-浮点执行策略}

长时间衰减的状态进入 float64 subnormal 区间（绝对值 $< 2.225\times 10^{-308}$）时，部分 CPU 的计算开销会显著上升。`NativeTarget`、`NativeBatchTarget` 与 `CppTarget` 提供 `denormal_mode`（默认 `"inherit"`，保持线程浮点环境不变）；显式设为 `"flush_to_zero"` 会在每次数值调用期间临时启用 x86_64 SSE2 的 DAZ/FTZ 并在调用结束恢复：

<<< @/../packages/fly_ruler/examples/core/subnormal.py#denormal-mode

::: warning 开启 `flush_to_zero` 会改变极小值行为

例如 `1e-310 * 1e308` 在启用 DAZ 后结果为 `0`（而非 `0.01`）。建议先用探针脚本评估数值影响后再决定是否开启：

```bash
python packages/fly_ruler/examples/core/subnormal.py --backend native --denormal-mode flush_to_zero --benchmark --output /tmp/subnormal-native
```

:::

## 2. 固定批量扩展 {#固定批量扩展}

使用 `targets.NativeBatchTarget(batch_size=..., num_threads=...)` 可编译出一次推进多条并行轨迹的 `BatchModel`（适合参数扫描与蒙特卡洛仿真）：

<<< @/../packages/fly_ruler/examples/core/native.py#05-codegen-2

`BatchModel` 的变量视图会增加前置批次维度 `(batch_size, dim)`，其余 `build` / `read` / `slice_for` 语义与标量视图保持一致。

## 3. 导出独立 C++ 工程与 PX4 模块

通过 `projects.export` 可以将模型导出为脱离 Python 的完整 C++ CMake 工程或 PX4 外部模块：

<<< @/../packages/fly_ruler/examples/core/artifacts.py#05-codegen-1

<<< @/../packages/fly_ruler/examples/core/artifacts.py#05-codegen-2

- **C++ 工程**：进入输出目录运行 `cmake -S . -B build && cmake --build build` 即可构建。
- **PX4 模块**：在 PX4 仓库根目录传入 `EXTERNAL_MODULES_LOCATION=<工程目录>` 进行编译。

### 在 C++ 中集成与调用

推荐通过 `artifacts.read_project` 读取工程元数据，生成短类型别名头文件，再链接 `project.description.library_target`：

```python
from pathlib import Path
from fly_ruler_core import artifacts

project = artifacts.read_project("exported-model")
cpp = project.description.cpp
Path("model_binding.hpp").write_text(
    f'#pragma once\n#include "{cpp.header}"\nusing Model = {cpp.model_type};\n'
)
```

C++ 消费侧通过静态只读接口 `Model::settings()`、`Model::layout()`、`Model::execution()` 获取步长与变量布局，并用 `model.initialize(x, xd, p)` 填入模型默认初值：

```cpp
#include "model_binding.hpp"
#include <array>

Model model("/path/to/native_resources.npz");
std::array<double, Model::N_X> x{};
std::array<double, Model::N_XD> xd{};
std::array<double, Model::N_P> p{};
model.initialize(x, xd, p);
const double dt = Model::settings().dt;
```

### 查询诊断目录

`Model::effect_catalog()` 无需构造模型就能枚举诊断的完整路径和组名，包括构建时裁掉的诊断。返回值为 `std::nullopt` 时，说明源产物没有完整目录；有值但为空，说明模型没有声明诊断。

```cpp
if (const auto catalog = Model::effect_catalog()) {
    for (const auto& entry : *catalog) {
        // entry.path 是公开完整路径，entry.group 是声明组名。
    }
}
```

读取数值仍通过 `Model::layout().space(Model::VariableSpace::effects)`，其变量和偏移只涵盖本次保留的诊断；全关时 `Model::N_E` 为零，目录仍可包含声明。用新版 FlyRuler 重新导出既有 C++ 工程即可获得查询接口。

::: details C++ 可变时长流、参数空间读取与工程搬迁

- **按完整路径读取参数矩阵**：通过 `Model::layout().space(Model::VariableSpace::p).read("Root.plant::matrix", p)` 读取矩阵切片。
- **C++ 可变时长流**：调用 `model.flow(t, x, xd, u, p, duration_s, x_flow)` 推进指定秒数（保持 `xd` 不变），同样提供 `continuous`、`constrain`、`observe` 与 `discrete` 入口。
- **工程保存与搬迁**：`SourceProject` 可经 `artifacts.save` 保存后搬迁到新目录并通过 `artifacts.read_project` 恢复：

<<< @/../packages/fly_ruler/examples/core/artifacts.py#project-restoration

:::

### 从保存的 CasADi 目标继续导出 {#从保存的-casadi-目标继续导出}

当已有保存的 CasADi `TargetProgram` 且不包含活跃资源或非空 literal 载荷时，可直接传给 `projects.export` 复用已保存的计算图，无需重新执行声明或重新注册算子提供者：

```python
from fly_ruler_core import projects, runtime, targets

model = runtime.bind("saved-casadi")
project = projects.export(
    model.target_program,
    target=targets.CppTarget(project_name="plant"),
    output_dir="build/plant",
)
```

## 4. 固定资源部署与多编译单元

native 与 C++ 导出支持两种固定资源部署方式（`NativeTarget` / `CppTarget` 默认 `"external_npz"`，`Px4Target` 默认 `"embedded"`）：

<<< @/../packages/fly_ruler/examples/core/native.py#native-resources

- **`external_npz`**：构造 `Model(resource_path)` 时一次性加载 `native_resources.npz`（通过 `ArtifactFile.NATIVE_RESOURCES` 定位），适合大型气动插值表。
- **`embedded`**：编译期将资源链接进只读数据段，运行时零外部文件依赖（适合 NuttX/PX4 等无文件系统环境）。

<<< @/../packages/fly_ruler/examples/core/native.py#c-units

::: details 进阶：多编译单元目录结构与 NPZ 阈值细节

- **多编译单元**：导出工程包含 `units/plan.json`、`units/model_internal.h`、`units/*.c`（按单元并行编译）及完整源码归档 `c_units.zip`（通过 `ArtifactFile.GENERATED_C_UNITS` 定位）。
- **外置阈值**：声明阶段超过 `externalize_threshold`（默认 1024）个元素的数组写入 `assets.npz`，可通过 `build_options(BuildOptions(externalize_threshold=...))` 调整。
- **非有限默认值**：状态、离散状态或参数的默认值只要包含 NaN 或正负无穷，就整体写入数值资产，不受阈值限制。例如，`fr.param("bounds", default=[-np.inf, np.inf])` 在保存并重新绑定后仍保留两个无穷值的符号。
- **用户算子导出**：包含 `fr.math.call` 的模型在首次导出 C 时需注册支持 `codegen` 能力的 CasADi 符号实现。

:::

## 常见报错排查

并非所有符号算子都支持 C 代码生成（例如 CasADi SX 不支持 `stop_gradient`），遇到不支持的算子时会抛出携带 `backend`、`operation` 与 `path` 的能力错误：

<<< @/../packages/fly_ruler/examples/core/artifacts.py#05-codegen-3

| 现象 | 排查方向 |
| --- | --- |
| Windows 编译 native 失败 | 确认从 `x64 Native Tools Command Prompt` 启动，且 `configure.log`/`build.log` 无缺失 SDK 或路径问题 |
| 找不到 `objcopy` 或 `embedded` 报错 | macOS 暂不支持 `embedded`（改用 `external_npz`）；Windows 需指定支持 `pe-x86-64` 的 GNU `objcopy` |
| C++ 构造时报资源缺失或校验失败 | 确认向 `Model(resource_path)` 传入了对应工程的 `native_resources.npz` 路径 |
| `BackendCapabilityError` | 检查提示的 `operation` 与 `path`，更换支持的算子或目标后端 |

## 下一步

- [目标类型 API](/api/core/targets) 与 [工程导出 API](/api/core/projects)
- [设置编译选项](/guide/delivery/compile-options)：缓存复用与依赖裁切
- [从保存产物生成 ROS 2 工程](/guide/components/ros2/generate)：复用 CasADi 目标或已有的 C++ 源码工程
