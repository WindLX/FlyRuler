# 代码生成与产物

除了在 Python 进程里直接跑的 NumPy / CasADi / JAX / PyTorch 后端，core 还能把同一个模型变成别的形态：编译成本机 native 扩展在 Python 里按批调用，或者导出成一个能独立构建的 C++ 工程与 PX4 模块。这一章讲这三条出口，以及生成器在导出时读到的那些元数据。

对应示例：`packages/fly_ruler/examples/core/native.py`（native 与固定批量）与 `packages/fly_ruler/examples/core/artifacts.py`（C++ / PX4 导出、能力错误）。

## 最小可运行：native 扩展

先用 CasADi 后端编出一个基准模型，再把它转换成标量 native 产物：

<<< @/../packages/fly_ruler/examples/core/native.py#05-codegen-1

`fr.targets.NativeTarget(build_type="Release")` 描述产物形态，`compiler.convert(model, target=...)` 从已有模型派生新形态；返回的 `NativeModel` 用起来和普通模型一样——`discrete_fn(t, x, xd, u, p)` 的入参已经是宿主 NumPy 数组（先用 `model.to_numpy(...)` 转过去），`scalar.provenance.kind` 是 `TargetKind.NATIVE`。这一步会调用本机 C++ 工具链，示例因此把它放在 `--native` 开关后面。

### CMake 构建设置

让生成 C 与 C++ 包装代码以两个任务并行构建：

```python
build = fr.targets.NativeBuildOptions(parallel_jobs=2, verbose=True)
native = compiler.convert(model, target=fr.targets.NativeTarget(build=build))
```

`NativeBatchTarget(batch_size=4, build=build)` 使用相同的构建选项。`parallel_jobs` 控制编译调度，批量目标的 `num_threads` 控制运行期 OpenMP 线程；模型分析与 cubic 融合构图发生在 CMake 之前。

| 设置 | Python 入口 | 环境入口 |
| --- | --- | --- |
| 构建类型 | target 的 `build_type`：Debug、Release、RelWithDebInfo、MinSizeRel | target 显式控制 |
| 编译并发数 | `NativeBuildOptions(parallel_jobs=2)` | `CMAKE_BUILD_PARALLEL_LEVEL` |
| 构建生成器 | `NativeBuildOptions(generator="Ninja")` | `CMAKE_GENERATOR` |
| C / C++ 编译器 | `cmake_defines={"CMAKE_C_COMPILER": "clang", "CMAKE_CXX_COMPILER": "clang++"}` | `CC` / `CXX` |
| Release 优化 flags | `cmake_defines={"CMAKE_C_FLAGS_RELEASE": "-O1 -DNDEBUG", "CMAKE_CXX_FLAGS_RELEASE": "-O1 -DNDEBUG"}` | `CFLAGS` / `CXXFLAGS` 初始化通用 flags |
| 模块链接 flags | `cmake_defines={"CMAKE_MODULE_LINKER_FLAGS": "…"}` | `LDFLAGS` |
| 关闭 LTO | `cmake_defines={"CMAKE_INTERPROCEDURAL_OPTIMIZATION": "OFF"}` | 使用显式配置变量 |
| 工具链文件 | `cmake_defines={"CMAKE_TOOLCHAIN_FILE": "toolchain.cmake"}` | `CMAKE_TOOLCHAIN_FILE` |

`cmake_defines` 的键是裸变量名，值是字符串，逐项作为独立的 `-D变量=值` 参数传给 CMake；flags 内的空格会保留。显式设置优先于 CMake 的环境初始化。`CMAKE_BUILD_TYPE` 和 `CMAKE_GENERATOR` 分别通过 target 的 `build_type` 与 build 的 `generator` 设置，`Python_EXECUTABLE` 由 FlyRuler 绑定到当前解释器。

需要指定优化等级时，修改对应构建类型的 `CMAKE_C_FLAGS_RELEASE` / `CMAKE_CXX_FLAGS_RELEASE`，因为通用 `CFLAGS="-O1"` 之后还可能叠加 Release 的优化 flags。native 扩展是 CMake MODULE 库，链接 flags 对应 `CMAKE_MODULE_LINKER_FLAGS`。FlyRuler 使用 pybind11 `NO_EXTRAS`，默认不启用跨单元 LTO/IPO；显式的 CMake IPO 配置仍会传入。[CMake flags](https://cmake.org/cmake/help/latest/variable/CMAKE_LANG_FLAGS_CONFIG.html)、[pybind11 构建说明](https://pybind11.readthedocs.io/en/stable/compiling.html)

`verbose=True` 在 `ArtifactFile.BUILD_LOG` 中保存实际编译与链接命令；`CompilerSpec(verbosity="debug")` 还会在终端实时输出。`cmake_configure` 与 `cmake_build` 分别计量配置和构建耗时。[CMake 命令说明](https://cmake.org/cmake/help/latest/manual/cmake.1.html)

显式 CMake 变量、生成器、C/C++ 工具身份、编译/链接 flags 等环境输入，以及 toolchain 文件本身的内容摘要进入 native 缓存键。并发数与日志详细程度不区分产物。toolchain 路径相对调用方当前目录解析；若它继续包含其他文件，修改那些间接依赖后使用 `cache_policy="rebuild"`。`Compiler.load()` 恢复已有二进制，不根据构建选项重编译。

cubic 融合节点的临时 CasADi Importer 仍使用独立的 O0 编译设置。`CMAKE_ARGS`、preset 和任意 build-tool 命令参数没有公开入口。

## 多编译单元与源码归档

native、C++ 和 PX4 导出使用同一份 C 符号/依赖计划。共享动力学、积分和资源函数各只有一个定义，大只读表放进独立数据文件；编译任务数现在可以同时作用于多个运算单元，不再只并行一个巨大 C 文件与 C++ 包装层。

- `units/plan.json`：源清单、函数与数据的归属、引用依赖，以及实际生成 C 的工作区尺寸。它描述发射结果，不记录工具链的 LTO/IPO 状态；构建设置与真实命令以 CMake 配置和构建日志为准。
- `units/model_internal.h`：内部声明与小型纯辅助函数；不改变公开 `combined.h` 的函数签名。
- `units/*.c`：模型入口、计算函数和数据。CMake 编译这份显式清单，默认保持 Release 优化且不启用跨单元 IPO。
- `combined.c`：仍可作为单编译单元入口，它包含上述文件；不要同时编译它和 `units/*.c`，否则会重复定义符号。
- `c_units.zip`：完整编译单元、内部头文件和计划的源码归档，由 `ArtifactFile.GENERATED_C_UNITS` 定位并随既有 artifact 校验。C++/PX4 工程导出会恢复这份源码树。冷编译只打包、不重复压缩大表；需要压缩传输时，可在外层打包整个产物。

<<< @/../packages/fly_ruler/examples/core/native.py#c-units

执行已有 native artifact 只需要保存的二进制，不需要这些 C 源码，也不会在加载时重新编译。需要一阶或更高阶 C 导数入口时，先在 CasADi 图上构造，再进行相同的 C 发射；native 的数值入口不增加运行期 AD。

## 固定批量扩展

批量产物一次推进多份并行状态，适合扫参、蒙特卡洛和批量仿真：

<<< @/../packages/fly_ruler/examples/core/native.py#05-codegen-2

`fr.targets.NativeBatchTarget(batch_size=4, num_threads=2, build_type="Release")` 给出批次大小与线程数，`compiler.convert(...)` 得到 `BatchModel`（provenance 为 `TargetKind.NATIVE_BATCH`）。批量模型的变量视图多一个维度：`batch.x.build({"Root.plant::state": np.array([[1.0], [0.5], [0.0], [-0.5]])})`，返回值形状是 `(batch_size, dim)`；`batch.x.batch_size`、`batch.x.kind`、`batch.x.read(...)` 与 `slice_for(...)` 的语义和标量视图一致。

native 转换沿用 CasADi 模型的 `settings.prune_unused`，并以该设置区分转换产物缓存键。该选项只控制 FlyRuler 在生成阶段保留哪些依赖分支；C++ 编译器仍可执行自己的优化。

同一套批量视图也服务于 PyTorch 后端：`TorchModel.batched(batch_size=B)` 复用标量编译函数得到可微的固定批视图，换 `B` 不重新编译，也不需要 C++ 工具链；两条路径的调用形状约定一致，见[运行与变量视图](04-run.md#pytorch-模型的求导与批量视图)。

## 导出 C++ 工程与 PX4 模块

工程导出把模型写成一个可以脱离 Python 构建的项目：

<<< @/../packages/fly_ruler/examples/core/artifacts.py#05-codegen-1

<<< @/../packages/fly_ruler/examples/core/artifacts.py#05-codegen-2

`fr.targets.CppTarget(project_name=...)` 与 `fr.targets.Px4Target(project_name=..., module_name=...)` 分别描述两种工程形态；`compiler.export(model, target=..., output_dir=...)` 的结果里，`output_dir` 是工程目录，`artifact.files` 列出生成的文件，`artifact.cache_hit` 说明是否复用了已有产物，`build_hint` 给出构建命令，`compilation_report` 与普通编译一样按阶段记账。C++ 工程用 CMake 构建（示例 `--build-cpp` 走 `cmake -S … -B …` 加 `cmake --build …`），PX4 模块用 `make px4_sitl EXTERNAL_MODULES_LOCATION=<工程目录>` 在 PX4 checkout 里构建（示例 `--px4-root`）。

同一模型、工程名和目标选项导出到新目录时可以命中原工程缓存；改变交付目录不会重新生成 C。返回的 `output_dir` 和 PX4 README/构建提示仍指向本次目的目录。目录已有内容时，显式用 `overwrite=True` 替换；不要为了避开旧文件而随意更改工程名。

## 生成器读什么

导出与转换都建立在一份「后端程序」描述上：`BackendProgram(source_code=..., runtime_functions=..., casadi_functions=...)` 把生成的源码、运行期函数对象与 CasADi 函数集放在一起，`model.inspect.program_sources["casadi"]` 能取到源码文本；`ResourceMap` 则将完整资源路径映射到固定 payload 数据（网格、表值、矩阵结构与系数），不是 Block 名到源码文件的索引。此处一阶模型没有查表资源，映射为空。

并非所有内建操作都适用于每个后端。例如 CasADi SX 不支持 `stop_gradient`；能力错误带有 `code`、`backend`、`operation`、`path` 与 `reason`：

<<< @/../packages/fly_ruler/examples/core/artifacts.py#05-codegen-3

## 将用户算子导出为 C

包含 `fr.math.call` 的模型沿用上述 native、C++ 与 PX4 出口。先注册等价的 CasADi 符号实现，并声明 `codegen` 能力；生成 C 时展开该符号实现，不保留 Python 回调。JAX 的自定义导数规则由 JAX 提供者执行，不自动转换为 CasADi 导数。定义、注册与加载的完整流程见[用户算子与自定义导数](08-operators.md)。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| native/批量转换失败 | 本机缺 C++ 工具链；示例用 `--native` 才会真正构建 |
| 批量输入形状不对 | 批量视图的每个量都多一维：状态用 `(batch_size, dim)` 构造，输入同理 |
| 工程导出后构建报错 | 先看 `build_hint`；C++ 用 CMake，PX4 需要在 PX4 checkout 里 `make` |
| 找不到生成的文件 | 读 `artifact.files`，不要靠猜目录结构 |
| 导出的东西是旧的 | `artifact.cache_hit` 为真时说明复用了缓存；改声明或换工程名后重编 |
| `BackendCapabilityError` | 目标后端不支持某个内建操作，按 `reason` 与 `path` 定位 |
| `OperatorError` | 根据算子 ID、节点路径和能力，检查显式注册、后端实现及修订 |
| 想在 native 里用 CasADi 类型 | native 产物收宿主 NumPy 数组，跨类型先用 `model.to_numpy(...)` |

## 这一章用到的 API

- [后端与目标](/api/core/targets)：`NativeBuildOptions`、`NativeTarget`、`NativeBatchTarget`、`CppTarget`、`Px4Target`
- [编译产物](/api/core/artifacts/index)：`save`、`inspect`、`load`、`export` 与 artifact 元数据
- [代码生成接口](/api/core/codegen/index)：`BackendProgram`、`ResourceMap`、`BackendCapabilityError`
- [运行期与变量视图](/api/core/runtime/index)：`NativeModel`、`BatchModel`、`BatchVariableView`
- [用户算子](/api/core/ops)：`OperatorDefinition`、`TensorSpec`、`AttributeSpec`、`BackendImplementation`、`register`
- [后端实现](/api/core/backends)与[后端协议](/api/core/backend_spec)：内建后端与自定义后端边界
