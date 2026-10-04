# 代码生成与产物

除了在 Python 进程里直接跑的 NumPy / CasADi / JAX 后端，core 还能把同一个模型变成别的形态：编译成本机 native 扩展在 Python 里按批调用，或者导出成一个能独立构建的 C++ 工程与 PX4 模块。这一章讲这三条出口，以及生成器在导出时读到的那些元数据。

对应示例：`packages/fly_ruler/examples/core/native.py`（native 与固定批量）与 `packages/fly_ruler/examples/core/artifacts.py`（C++ / PX4 导出、能力错误）。

## 最小可运行：native 扩展

先用 CasADi 后端编出一个基准模型，再把它转换成标量 native 产物：

<<< @/../packages/fly_ruler/examples/core/native.py#05-codegen-1

`fr.targets.NativeTarget(build_type="Release")` 描述产物形态，`compiler.convert(model, target=...)` 从已有模型派生新形态；返回的 `NativeModel` 用起来和普通模型一样——`discrete_fn(t, x, xd, u, p)` 的入参已经是宿主 NumPy 数组（先用 `model.to_numpy(...)` 转过去），`scalar.provenance.kind` 是 `TargetKind.NATIVE`。这一步会调用本机 C++ 工具链，示例因此把它放在 `--native` 开关后面。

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

## 生成器读什么

导出与转换都建立在一份「后端程序」描述上：`BackendProgram(source_code=..., runtime_functions=..., casadi_functions=...)` 把生成的源码、运行期函数对象与 CasADi 函数集放在一起，`model.inspect.program_sources["casadi"]` 能取到源码文本；`ResourceMap` 则把作用域映射到资源来源信息，例如 `{"Root.plant": {"source": "RatePlant"}}`。

不是所有 Python 代码都能进持久化 IR。`fr.math.custom_call(...)` 这类要在运行期调用任意 Python 函数的写法在声明期就会被拒绝，抛出的 `BackendCapabilityError` 带着 `code`、`backend`、`operation`、`path` 与 `reason`：

<<< @/../packages/fly_ruler/examples/core/artifacts.py#05-codegen-3

看到这个错误说明模型选了一条无法固化的路径，需要改写成 core 支持的算子，或者换用不要求持久化的后端。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| native/批量转换失败 | 本机缺 C++ 工具链；示例用 `--native` 才会真正构建 |
| 批量输入形状不对 | 批量视图的每个量都多一维：状态用 `(batch_size, dim)` 构造，输入同理 |
| 工程导出后构建报错 | 先看 `build_hint`；C++ 用 CMake，PX4 需要在 PX4 checkout 里 `make` |
| 找不到生成的文件 | 读 `artifact.files`，不要靠猜目录结构 |
| 导出的东西是旧的 | `artifact.cache_hit` 为真时说明复用了缓存；改声明或换工程名后重编 |
| `BackendCapabilityError` | 模型里有无法固化的 Python 调用，按 `reason` 与 `path` 定位后改写成 core 算子 |
| 想在 native 里用 CasADi 类型 | native 产物收宿主 NumPy 数组，跨类型先用 `model.to_numpy(...)` |

## 这一章用到的 API

- [后端与目标](/api/core/targets)：`NativeTarget`、`NativeBatchTarget`、`CppTarget`、`Px4Target`
- [编译产物](/api/core/artifacts/index)：`save`、`inspect`、`load`、`export` 与 artifact 元数据
- [代码生成接口](/api/core/codegen/index)：`BackendProgram`、`ResourceMap`、`BackendCapabilityError`
- [运行期与变量视图](/api/core/runtime/index)：`NativeModel`、`BatchModel`、`BatchVariableView`
- [后端实现](/api/core/backends)与[后端协议](/api/core/backend_spec)：内建后端与自定义后端边界
