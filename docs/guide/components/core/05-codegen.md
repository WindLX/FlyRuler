# 代码生成与产物

除了在 Python 进程里直接跑的 NumPy / CasADi / JAX 后端，core 还能把同一个模型变成别的形态：编译成本机 native 扩展在 Python 里按批调用，或者导出成一个能独立构建的 C++ 工程与 PX4 模块。这一章讲这三条出口，以及生成器在导出时读到的那些元数据。

对应示例：`packages/fly_ruler/examples/core/native.py`（native 与固定批量）与 `packages/fly_ruler/examples/core/artifacts.py`（C++ / PX4 导出、能力错误），以及 `packages/fly_ruler/examples/core/subnormal.py`（浮点策略、归档恢复与后端对照）。

## 最小可运行：native 扩展

从同一份模型程序生成标量 native 目标，再绑定可执行实例：

<<< @/../packages/fly_ruler/examples/core/native.py#05-codegen-1

`targets.NativeTarget(build_type="Release")` 描述产物形态，`compiler.compile(model.program, target=...)` 生成目标程序，`runtime.bind(...)` 绑定得到 `NativeModel`。它用起来和普通模型一样——`discrete_fn(t, x, xd, u, p)` 的入参已经是宿主 NumPy 数组（先用 `model.to_numpy(...)` 转过去），`scalar.target_program.description.kind` 是 `TargetKind.NATIVE`。这一步会调用本机 C++ 工具链，示例因此把它放在 `--native` 开关后面。

### 各平台的编译与运行依赖

native 会在当前操作系统上编译 Python 扩展，不是交叉编译入口。Python、编译器目标和扩展架构必须一致；例如 Windows x64 Python 应配 MSVC x64。CMake 显式绑定当前 Python 解释器，不要复用其他系统的 `.venv`、构建目录或扩展文件。

所有平台都需要 Python 3.12+、已安装的 `fly-ruler` 及其 Python 依赖、CMake 3.20+、支持 C++17 的 C/C++ 工具链和构建执行器。CasADi 用于生成 C，pybind11 提供包装层头文件和 CMake 配置；两者随 Python 包依赖安装，不需要另装独立 CasADi SDK。Python 必须包含开发头文件与该平台所需的链接文件。[pybind11 构建说明](https://pybind11.readthedocs.io/en/stable/compiling.html)

| 平台 | 本地工具链 | 构建执行器与补充依赖 |
| --- | --- | --- |
| Linux | GCC/G++ 或 Clang，系统 libc 开发文件、链接器，当前 Python 对应的开发文件 | Ninja 或 Make；batch 多线程需要对应 OpenMP 库；embedded 需要能输出目标 ELF 的 GNU objcopy 或适配的 llvm-objcopy |
| Windows x64 | Visual Studio Build Tools 的 MSVC x64/x86 组件与 Windows SDK，x64 Python | 推荐 Ninja；也可用 Visual Studio generator。先加载 x64 开发者环境；embedded 额外需要支持 `pe-x86-64` 的 GNU objcopy |
| macOS | Xcode Command Line Tools 的 Clang、系统 SDK，与 Python 架构一致 | Ninja 或 Make；OpenMP 需另配兼容运行库。当前 embedded 适配器没有 Mach-O 对象输出，应选择 external_npz |

Linux 的 Debian/Ubuntu 环境通常使用 `build-essential`、`python3-dev`、`cmake`、`ninja-build` 和 `binutils`；`python3-dev` 必须匹配实际 Python，不能用系统旧版本的头文件替代当前解释器。macOS 的系统工具由 [Xcode Command Line Tools](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools/) 提供。

Windows 安装 [C++ Build Tools](https://learn.microsoft.com/en-us/cpp/overview/acquire-msvc?view=msvc-170) 的 C++ 桌面开发组件和 Windows SDK，然后从 **x64 Native Tools Command Prompt** 运行 Python，或先调用安装目录下的 `Common7\Tools\VsDevCmd.bat -arch=x64 -host_arch=x64`。仅把 `cl.exe` 放到 PATH 不够：编译还需要正确的 INCLUDE、LIB 与 SDK 环境。使用 Ninja 时可显式指定：

```python
from fly_ruler_core import runtime

from fly_ruler_core import artifacts, compiler, targets

build = targets.NativeBuildOptions(
    cmake_args=(
        "-G", "Ninja",
        "-DCMAKE_C_COMPILER=cl",
        "-DCMAKE_CXX_COMPILER=cl",
        "-DCMAKE_OBJCOPY=C:/binutils/w64devkit/bin/objcopy.exe",
    ),
)
native = runtime.bind(
    compiler.compile(model.program, target=targets.NativeTarget(build=build))
)
```

Windows 编译使用独立的短临时工作区，完成后将扩展直接发布到正式 native artifact，再加载；`src/` 只保存生成源码，不额外保留一份扩展。完整缓存路径不会叠加到 MSVC 的 PDB 探测路径。源码和 `configure.log`、`build.log` 保留在 artifact。

`CMAKE_OBJCOPY` 仅在 embedded 资源打包时需要。当前 Windows 资源构建使用 GNU binary→COFF 路径；不能仅凭名称将 llvm-objcopy 当作等价替代。w64devkit 可单独提供 objcopy，不要把其 GCC 目录加入 MSVC 的 PATH。external_npz 的 ZIP reader 随生成工程提供，不要求另装系统 zlib。

缓存与归档只支持当前 schema 8 / layout_version 2；升级前生成的产物须从模型声明重新编译，不提供旧布局迁移或兼容加载。新归档仍可通过 `artifacts.save` 保存并搬迁。

Windows 下仍传普通 `Path` 或字符串；FlyRuler 自动规范化相对段，在文件读写、复制、锁和扩展/NPZ 装载处处理 extended 路径，不要求开启系统 `LongPathsEnabled`。CMake/MSVC 继续使用短工作区，不能据此推断任意外部工具也支持长路径。单个文件名或目录名仍须满足文件系统限制。

遇到构建错误，先检查 `model.artifact` 所指目录中的 `configure.log` 与 `build.log`；构建失败时报告会给出保留的 staging 目录。复制失败还保留阶段、源/目标绝对路径及长度、父目录状态和原始系统错误。可临时仅将 `OperationContext.store` 改为短绝对路径，判断是否与路径相关；这只是定位方法，不是正常使用的前提。

**构建 FlyRuler 自身**与**编译一个模型**不同：从源码构建 FlyRuler wheel 还需要 Rust/Cargo 和 maturin；安装已有 wheel 后，模型 native 编译不调用 Rust。执行已编译的模型则不再需要 CMake、编译器或 objcopy，但仍需要匹配的 Python ABI、平台/CPU 架构和编译器运行库；Windows 使用匹配的 MSVC 运行库，启用 OpenMP 的模型还需对应运行库。external_npz 必须与扩展一起保留资源文件，embedded 不依赖旁路运行资源。运行环境仍按 FlyRuler 的包依赖安装，不能只复制单个 `.pyd` 或 `.so` 代替模型归档。

交付到没有 Build Tools 的 Windows x64 机器时，安装版本不低于构建工具的 [Visual C++ v14 Redistributable x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170)。Linux 的运行库还包含所用 C++ 标准库与兼容的 libc；在新发行版编出的扩展不能据此保证兼容旧 glibc。OpenMP 是批量**并行**的依赖，不是批量 ABI 的前提：未找到它时仍可生成串行批量扩展。仅设置 num_threads 不代表已启用并行，应检查构建日志中的 OpenMP 检测与 ENABLE_OPENMP 编译定义。

### 在一个进程中运行多个实例

新编译的 native 产物支持“实例间并行、实例内串行”。从同一目标产物再次 `runtime.bind(...)` 会创建新的执行上下文，不重复编译；两个实例共享扩展代码和固定只读资源，各自拥有可变工作区。`b = a` 只是同一对象的别名，不会创建第二个实例。

<<< @/../packages/fly_ruler/examples/core/native.py#native-concurrency

五个数值入口 `continuous_fn`、`discrete_fn`、`observe_fn`、`constrain_fn` 和 `flow_fn` 都在纯计算区释放 GIL。同一实例跨入口的调用会排队，不同实例可同时计算。每条轨迹应独立维护 `x/xd/p`；调用期间不得由其他线程修改输入数组，返回数组由各次调用独立持有。固定资源不是可写参数。

NativeBatchTarget 同样按实例隔离，实例内使用自己的 OpenMP worker 工作区。外层线程数会与各实例的 `num_threads` 相乘：多个标量实例适合独立任务，大量同构样本优先使用 batch。很小的计算可能受 Python 调度和数组转换开销支配，不保证线程更快。

加载不会重新编译二进制或补入新能力；格式版本不支持时，先恢复模型程序再生成新目标。自定义原生算子不得依赖未同步的全局可变状态；其第三方依赖也需支持重入。本功能不声明支持无 GIL Python 或子解释器。

### CMake 构建设置

让生成 C 与 C++ 包装代码以两个任务并行构建：

```python
from fly_ruler_core import runtime

from fly_ruler_core import OperationContext, artifacts, compiler, targets

context = OperationContext(parallel_jobs=2, build_verbose=True, stream_output=True)
native = runtime.bind(
    compiler.compile(
        model.program, target=targets.NativeTarget(),
        context=context,
    )
)
```

`NativeBatchTarget(batch_size=4)` 使用相同的操作环境；需要指定生成器或 flags 时，通过 target 的 `build=NativeBuildOptions(...)` 传入内容配置。`parallel_jobs` 控制编译调度，批量目标的 `num_threads` 控制运行期 OpenMP 线程；模型分析与 native 资源构图发生在 CMake 之前。

| 设置 | Python 入口 | 环境入口 |
| --- | --- | --- |
| 构建类型 | target 的 `build_type`：Debug、Release、RelWithDebInfo、MinSizeRel | target 显式控制 |
| 编译并发数 | `OperationContext(parallel_jobs=2)` | `CMAKE_BUILD_PARALLEL_LEVEL` |
| 构建生成器 | `cmake_args=("-G", "Ninja")` | `CMAKE_GENERATOR` |
| C / C++ 编译器 | `cmake_args=("-DCMAKE_C_COMPILER=clang", "-DCMAKE_CXX_COMPILER=clang++")` | `CC` / `CXX` |
| Release 优化 flags | `cmake_args=("-DCMAKE_C_FLAGS_RELEASE=-O1 -DNDEBUG", "-DCMAKE_CXX_FLAGS_RELEASE=-O1 -DNDEBUG")` | `CFLAGS` / `CXXFLAGS` 初始化通用 flags |
| 模块链接 flags | `cmake_args=("-DCMAKE_MODULE_LINKER_FLAGS=…",)` | `LDFLAGS` |
| 关闭 LTO | `cmake_args=("-DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF",)` | 使用显式配置变量 |
| 工具链文件 | `cmake_args=("--toolchain", "toolchain.cmake")` | `CMAKE_TOOLCHAIN_FILE` |
| 初始缓存脚本 | `cmake_args=("-C", "initial.cmake")` | 无 |

`cmake_args` 是有序 argv，不是 shell 命令字符串。`"-DCMAKE_CXX_FLAGS_RELEASE=-O1 -DNDEBUG"` 是一个元素，flags 内的空格不拆分；`-DNAME:TYPE=VALUE`、`-D` 与值分开、`-G/-A/-T` 的紧凑或分开写法都可使用。`-D` 和 `-C` 按传入顺序生效，重复定义遵循 CMake 的规则。普通 configure 选项交给 CMake 校验；源/构建目录、输出目录和当前 Python 解释器由库管理，构建类型只通过 target 的 `build_type` 设置。不能传入 `--build`、`--install`、`-P`、`-E` 等其他模式、帮助/版本或改变工作目录的 preset。[CMake configure 参数](https://cmake.org/cmake/help/latest/manual/cmake.1.html#options)

工具链探测和实际构建共用一次固定的参数、环境及工作目录。显式 `-C`、toolchain 和编译器路径相对调用 `compiler.compile` 时的工作目录解析；含空格路径保留为一个元素。其他配置变量仍遵循各自的 CMake 语义。显式生成器、平台和工具集优先于环境默认值；Windows 仅在适用的 Visual Studio 生成器没有指定平台时补入 `-A x64`。

`-C` 和 toolchain 是可信的可执行 CMake 脚本，不是数据文件；工具链探测与实际配置都可能执行它们，脚本应适用于这两个工程。探测和真实工程选到不同编译器时构建失败，不发布目标。完整 argv、相对路径基准、实际工具链和显式脚本内容参与目标身份；脚本包含的其他文件、外部库或未跟踪的环境改变后，使用 `OperationContext(cache="refresh")` 重建。保存的目标记录请求与有效构建事实，`artifacts.read_target → runtime.bind` 不需要原脚本或 CMake。

`CMAKE_C_FLAGS_RELEASE` / `CMAKE_CXX_FLAGS_RELEASE` 只作用于 Release 配置，通用 `CFLAGS` / `CXXFLAGS` 初始化的 flags 仍可叠加。native 是 CMake MODULE 库，链接选项对应 `CMAKE_MODULE_LINKER_FLAGS`。默认不启用跨单元 LTO/IPO；显式配置仍会传入。[CMake flags](https://cmake.org/cmake/help/latest/variable/CMAKE_LANG_FLAGS_CONFIG.html)、[pybind11 构建说明](https://pybind11.readthedocs.io/en/stable/compiling.html)

`OperationContext(build_verbose=True)` 让构建日志包含实际编译与链接命令。`stream_output=True` 将 CMake configure/build 的 stdout 与 stderr 合并后逐行同步到 Python stdout，同时完整保存 `CONFIGURE_LOG` / `BUILD_LOG`；它不依赖 `OperationContext.verbosity`，也不影响缓存身份。默认 `True`；设置 `stream_output=False` 可关闭 stdout 转发。原有 `verbosity="debug"` 仍会转发到调试终端。两者同时启用时，CMake 原始输出只转发到 stdout，不重复写入调试终端。`compiler.compile` 在缓存查找前执行工具链探测；命中后跳过模型生成与扩展构建，不重放旧日志。`read_target → bind` 完全不执行 CMake。`cmake_configure` 与 `cmake_build` 分别计量配置和构建耗时。[CMake 命令说明](https://cmake.org/cmake/help/latest/manual/cmake.1.html)

显式 CMake 变量、生成器、C/C++ 工具身份、编译/链接 flags 等环境输入，以及 toolchain 文件本身的内容摘要进入 native 缓存键。并发数与日志详细程度不区分产物。toolchain 路径相对调用方当前目录解析；若它继续包含其他文件，修改那些间接依赖后使用 `cache="refresh"`。`runtime.bind()` 恢复已有二进制，不根据构建选项重编译。

`CMAKE_ARGS`、preset 和任意 build-tool 命令参数没有公开入口。

## Subnormal 浮点执行策略

长时间衰减的状态可能进入 float64 的 subnormal 区间（绝对值小于约 $2.225\times10^{-308}$）。部分 CPU 的这些运算明显慢于普通数值；这属于执行线程的浮点环境，不是 CasADi 生成 C 代码独有的问题。

`NativeTarget`、`NativeBatchTarget` 和 `CppTarget` 提供 `denormal_mode`，默认 `"inherit"`：不读写线程浮点控制寄存器，保持调用环境。显式选择 `"flush_to_zero"` 会在每次数值调用内启用输入 DAZ 与结果 FTZ；调用结束恢复原来的这两项设置，保留运算新增的 sticky 异常标志、舍入方式和异常屏蔽设置。batch 在每个实际 OpenMP worker 内应用并恢复；没有 OpenMP 时在串行执行线程内应用。

<<< @/../packages/fly_ruler/examples/core/subnormal.py#denormal-mode

独立工程使用 `CppTarget(denormal_mode="flush_to_zero")`。首版适配 x86_64 的 SSE2/MXCSR，要求 CPU 同时支持 FTZ 与 DAZ；不支持的显式策略报错，不静默降级。`Px4Target` 当前只接受 `"inherit"`。模式与 `resource_mode` 独立，进入缓存身份和产物元数据；加载时从目标产物恢复相同模式。缺失该字段的 native 归档拒绝加载。

**flush 会改变数值结果。** 例如 `1e-310 * 1e308` 在保留 subnormal 的环境中约为 `0.01`，启用 DAZ 后为零。它不修改 ODE、积分器或状态存储，不用阈值清洗数组，也不开启 fast-math。AD 仍对应声明的数学表达式；普通数值域的导数不变，但不能将截断边界附近的机器执行当作光滑实数函数。

NumPy、CasADi、JAX 不提供这个作用域配置；它们受当前 CPU 线程、编译器或设备自己的浮点规则影响，不能把 `inherit` 理解成跨后端强制保留 subnormal。用同一合成探针检查实际环境：

```bash
uv run python packages/fly_ruler/examples/core/subnormal.py --backend numpy --output /tmp/subnormal-numpy
uv run python packages/fly_ruler/examples/core/subnormal.py --backend native --denormal-mode flush_to_zero --benchmark --output /tmp/subnormal-native
```

native 模式的示例还会保存归档，并从目标产物恢复运行、对拍结果。

`--backend` 还接受 `casadi`、`jax` 和 `native-batch`。报告保存五个数值入口的结果及位表示；基准交替测量同一核的普通与晚期 subnormal 快照，保存完整时间系列。先用代表性的模型与精度指标判断是否启用，再测实际应用性能，不以合成速度比代替服务验收。

## 多编译单元与源码归档

native、C++ 和 PX4 导出使用同一份 C 符号/依赖计划。共享动力学、积分和资源函数各只有一个定义，固定资源通过只读输入绑定，避免生成大型数值初始化器；编译任务数现在可以同时作用于多个运算单元，不再只并行一个巨大 C 文件与 C++ 包装层。

- `units/plan.json`：源清单、函数与数据的归属、引用依赖，以及实际生成 C 的工作区尺寸。它描述发射结果，不记录工具链的 LTO/IPO 状态；构建设置与真实命令以 CMake 配置和构建日志为准。
- `units/model_internal.h`：内部声明与小型纯辅助函数；与私有 `combined.h` 一起使用工程专属 C 符号。
- `units/*.c`：模型入口、计算函数和数据。CMake 编译这份显式清单，默认保持 Release 优化且不启用跨单元 IPO。
- `combined.c`：仍可作为单编译单元入口，它包含上述文件；不要同时编译它和 `units/*.c`，否则会重复定义符号。
- `c_units.zip`：完整编译单元、内部头文件和计划的源码归档，由 `ArtifactFile.GENERATED_C_UNITS` 定位并随既有 artifact 校验。C++/PX4 工程导出会恢复这份源码树。冷编译只打包、不重复压缩大表；需要压缩传输时，可在外层打包整个产物。

<<< @/../packages/fly_ruler/examples/core/native.py#c-units

执行已有 native artifact 不需要这些 C 源码，也不会在加载时重新编译；external_npz 模式还需要同一归档内的资源 NPZ。需要一阶或更高阶 C 导数入口时，先在 CasADi 图上构造，再进行相同的 C 发射；native 的数值入口不增加运行期 AD。

## 固定资源的两种部署方式

默认使用外置压缩资源：

<<< @/../packages/fly_ruler/examples/core/native.py#native-resources

两者都按原来的 `continuous_fn`、`discrete_fn` 和 `flow_fn` 调用，不需要传入资源数组。`external_npz` 由 C++ 初始化时一次性读取、解压并校验模型绑定的 NPZ，之后只读计算；Python 不加载并转交运行表。`embedded` 在构建时把原始对齐数据转换为目标对象，链接进只读数据段，最终运行不依赖旁路 NPZ/BIN。构建输入和可恢复的系统归档仍会保留。

`NativeTarget`、`NativeBatchTarget` 和 `CppTarget` 默认 `external_npz`，`Px4Target` 默认 `embedded`。模式只影响这些 CasADi 派生目标，普通 CasADi、NumPy、JAX 不变。模式改变会产生不同缓存身份；资源不是可任意替换或热更新的用户参数，`p` 仍保持可变。

外置 C++ 模型通过 `Model(resource_path)` 显式指定资源 NPZ。资源位于工程身份目录，通过 `ArtifactFile.NATIVE_RESOURCES` 定位；CMake 不把它复制为公共文件名，smoke 必须接收资源路径参数，库也不推断资源位置。搬迁时部署对应 NPZ，或选择 embedded。缺失、损坏或与模型不匹配的资源在构造阶段报错。

内嵌工程要求目标工具链具有可用的 binary-to-object 工具；不支持的架构或模式会明确报错。PX4 必须按实际板卡检查 flash、RAM、链接映射和启动行为：只读段的位置取决于链接脚本，不能仅从 embedded 模式推断零 RAM 占用。NuttX 工程使用 embedded；需要文件系统的 external_npz 不能直接用于该目标。

资源 ABI v1 的低层 C 入口在原参数末尾增加资源输入（flow 位于 duration 后），使用紧凑 sparsity 描述；它不提供 `casadi/mem.h` 的 `*_functions()` 便利表。手写低层调用方应按 `units/plan.json` 中的版本和 `*_work()` 分配工作区，并绑定非空只读资源指针；未绑定时返回非零状态，不生成与资源等大的默认零表。普通输入保留 CasADi 的空指针零值语义，普通模型调用及生成的 C++ wrapper 已处理这些细节。

### NPZ 在哪里生成，包含什么

数值字面量、默认值和资源数组使用同一载荷入口。需要改变外置阈值时，在创建常量及构建模型的上下文中配置：

```python
from fly_ruler_core import runtime

from fly_ruler_core import artifacts, compiler
from fly_ruler_core import BuildOptions, build_options

with build_options(BuildOptions(externalize_threshold=256)):
    builder = System.build("Root")
program = compiler.prepare(builder)
model = runtime.bind(compiler.compile(program))
```

通常只有严格超过默认阈值 1024 个元素的数组才外置。状态、离散状态或参数的默认值只要包含 NaN 或正负无穷，就整体写入数值资产，不受阈值限制。例如，`fr.param("bounds", default=[-np.inf, np.inf])` 在保存并重新绑定后仍保留两个无穷值的符号。

阈值按每个声明源物理数组的元素数计算，不是字节数、逻辑矩阵面积或模型总数；稀疏矩阵系数和各索引数组分别判断。上下文退出后恢复外层策略，并发构建互不改变策略。作用域外预先创建的常量内联保存数值，随后可被多个声明独立消费；策略属于声明载荷编码，不属于模型数值设置或部署 target。

每个数组先获得包含 dtype、shape、用途和内容身份的引用，再选择 inline 或 external 编码。声明时保存数值快照，之后修改调用者数组不改变模型。阈值不改变数学语义、稀疏结构或 native 资源绑定。

| 数值入口 | 托管的数组 |
| --- | --- |
| `fr.math.vector(...)`、矩阵表达式、输出字面量和普通运算的数值数组操作数 | 固定字面量；包含 Bool 数组和作用域外创建的表达式常量 |
| 构建作用域内 `fr.math.matrix(数值常量, sparse=...)` | 稠密或紧凑矩阵系数；稀疏模式另含行指针和列索引 |
| `fr.param(default=...)`、`fr.state(default=...)`、`fr.dstate(default=...)` | 三个可变空间的默认值，共用数值和精确 shape 校验；param 可从默认值推断 shape |
| `fr.resource.interpolator(...)` | 网格、原表值；cubic 的系数、跨度边界及局部基函数由 compiler.prepare 另行准备并保存 |
| `fr.resource.matrix_table(...)` | 插值数组及可选紧凑矩阵结构；支持集取所有节点的非零位置并集 |

含符号的表达式仍保持符号依赖，不根据 default 判定结构零；`zeros/ones/eye` 等算法构造不会为托管而展开为大数组。形状、轴等静态算子属性也不当作数值资源。默认值只初始化 `p/x/xd`，这些空间之后仍可改变；例如 list `[[1.], [2.]]` 与同值 NumPy 数组都保留 `(2, 1)`。

完整归档从声明/模型拥有的资产保存数据，目标运行包从计划筛选活资产；两者用途不同：

- **系统源资产 `assets.npz`**：系统 artifact 发布或 `artifacts.save(program)` 时，将计划引用的 external 数组写入 NPZ，inline 数值随 IR 保存。清单包含默认值、资源数组和表达式字面量；没有外置数组时不产生此文件。
- **native 运行资源 `resources/<身份>/native_resources.npz`**：native/native_batch 转换及 C++/PX4 工程导出时，选择活的固定资源和字面量，派生内核消费布局。这里没有大小阈值：linear 网格/节点、cubic 几何/系数、固定矩阵值及必要索引、固定字面量统一绑定资源。运行中的参数和状态仍由调用方持有；C++ 工程另外将非零初始化默认值放入同一资源包，initialize 将其复制到可写缓冲。embedded 使用同一布局生成 BIN，再转换成只读对象，不生成运行 NPZ。

cubic 原始采样表保留在系统源资产，不重复打包为运行节点表。默认裁剪不带入未使用表达式和资源；关闭裁剪则保留计划资源。查询坐标、动态矩阵系数及右端项继续走原有运行输入。

两者都是标准 ZIP/DEFLATE 容器，条目是数值 `.npy`，不是 JSON 列表、pickle 或生成 C 后提取的数组。`assets.npz` 按 `asset_key` 保存各自 shape/dtype 的数组；native 运行包则只有两个 NPY v1 条目：

| NPZ 键 | 数值格式 | 含义 |
| --- | --- | --- |
| `values` | 小端 float64，C 顺序，一维 `(count,)` | 按消费布局预排后的网格、节点/系数、矩阵值及必要索引；视图之间填零对齐到 64 字节 |
| `identity` | uint8，一维 | 模型 artifact 身份的 ASCII 字节 |

相邻的 `native_resources.json` 描述 ABI/layout/adapter 版本、模型身份、总长度及每个视图的 path、role、shape、offset/count、dtype、顺序、对齐及源资产身份 `source_assets`。offset/count 以 float64 元素为单位；稀疏索引也按可精确表示的 float64 整数存储，内核读取后转成索引。生成的 C++ adapter 校验包身份、精确 NPY 头、长度和 CRC，不能用另一份同 shape 数据替换。Python 扩展只传入 artifact 定位的路径，由 C++ 一次性加载。

字面量在进入模型表达式时登记，不扫描无关 Python 对象，也不从生成 C 中反向提取数组。可用 `model.artifact.file(ArtifactFile.NATIVE_RESOURCES)` 定位外置运行包；源资产沿系统 artifact 的 `ArtifactFile.ASSETS` 定位。

## 固定批量扩展

批量产物一次推进多份并行状态，适合扫参、蒙特卡洛和批量仿真：

<<< @/../packages/fly_ruler/examples/core/native.py#05-codegen-2

`targets.NativeBatchTarget(batch_size=4, num_threads=2, build_type="Release")` 给出批次大小与线程数，`runtime.bind(compiler.compile(program, target=...))` 得到 `BatchModel`（`target_program.description.kind` 为 `TargetKind.NATIVE_BATCH`）。批量模型的变量视图多一个维度：`batch.x.build({"Root.plant::state": np.array([[1.0], [0.5], [0.0], [-0.5]])})`，返回值形状是 `(batch_size, dim)`；`batch.x.batch_size`、`batch.x.kind`、`batch.x.read(...)` 与 `slice_for(...)` 的语义和标量视图一致。

native 目标生成沿用明确的生成选项，并以该设置区分转换产物缓存键。该选项只控制 FlyRuler 在生成阶段保留哪些依赖分支；C++ 编译器仍可执行自己的优化。

## 导出 C++ 工程与 PX4 模块

工程导出把模型写成一个可以脱离 Python 构建的项目：

<<< @/../packages/fly_ruler/examples/core/artifacts.py#05-codegen-1

<<< @/../packages/fly_ruler/examples/core/artifacts.py#05-codegen-2

`targets.CppTarget(project_name=...)` 与 `targets.Px4Target(project_name=..., module_name=...)` 分别描述两种工程形态；`projects.export(model.program, target=..., output_dir=...)` 的结果里，`output_dir` 是工程目录，`artifact.files` 列出生成的文件，`artifact.cache_hit` 说明是否复用了已有产物，`build_hint` 给出构建命令，`compilation_report` 与普通编译一样按阶段记账。C++ 工程用 CMake 构建（示例 `--build-cpp` 走 `cmake -S … -B …` 加 `cmake --build …`），PX4 模块用 `make px4_sitl EXTERNAL_MODULES_LOCATION=<工程目录>` 在 PX4 checkout 里构建（示例 `--px4-root`）。

### 从 C++ 读取设置与初值

每个工程的公共头、C++ 类型和 CMake 链接目标都由完整工程身份隔离；`project_name` 只是显示名。消费接口从可恢复对象读取，不按显示名拼接：

```python
from fly_ruler_core import artifacts

project = artifacts.read_project("exported-model")
cpp = project.description.cpp
print(cpp.header, cpp.model_type, project.description.library_target)
# 在消费者目录生成自己的短类型别名，不修改 core 工程。
from pathlib import Path
Path("model_binding.hpp").write_text(
    f'#pragma once\n#include "{cpp.header}"\n'
    f"using Model = {cpp.model_type};\n"
)
```

消费者 CMake 通过 `include(<工程>/cmake/model.cmake)` 添加数学库，链接 `project.description.library_target` 给出的目标；该目标公开 `include/`，内核、vendor 与资源目录保持私有。PX4 导出在自己的模块目录提供同一数学库入口，`module_target` 则是部署模块目标。独立工程的 smoke 可执行目标名由 `description.smoke_target` 给出。

生成的包装类直接提供模型设置，不必在 ROS2 参数或 CMake 中重复写步长：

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

`settings()` 返回 `dt`、规范积分器名和 SO(3) 积分方式；`layout()` 返回变量空间、完整路径、维度、偏移、单位、说明、逻辑类型、流形和状态／切空间配对；`execution()` 返回实际入口、形状和时间契约；`generation()` 提供模型／工程身份、构建要求、资源方式、来源版本与优化决策。这四个入口都是静态只读查询，不需要先构造实例，不解析 JSON。

按空间和完整路径读取参数矩阵：

```cpp
using VariableSpace = Model::VariableSpace;
const auto& parameters = Model::layout().space(VariableSpace::p);
// 使用你自己的变量完整路径；矩阵切片按行优先展开。
auto matrix = parameters.read("Root.plant::matrix", p);
const auto& info = Model::variable(VariableSpace::p, "Root.plant::matrix");
```

external_npz 且存在资源的模型要求显式传入非空资源路径；embedded 或无资源模型使用 `Model model;`。构造完成即表示全部数值资源、初值资源和工作区齐备，initialize 不再具有“未加载默认值”的中间状态。上例是外置资源模型的用法。

`initialize(x, xd, p)` 按模型默认值打包初态，缺失切片填零，保留矩阵行优先和有符号零，不隐式归一化姿态。也可用 `initialize(VariableSpace::p, p)` 单独重置参数。非零初值复用资源包，不展开成大型 C++ 数组；参数仍是可变的调用输入。

`Buffer(ptr, count)` 和 `ConstBuffer(ptr, count)` 不拥有内存，可直接从 `std::array` 构造。所有数值函数只接收带长度视图；`std::array` 可直接传入，其他内存使用 `{pointer, count}`。长度不符或初始化非 x/xd/p 空间抛出 `std::invalid_argument`，未知路径／空间抛出 `std::out_of_range`。空空间接受空视图。缓冲区必须活到调用结束，数值输入输出不重叠；仿真时间仍由调用方按 `dt` 推进。

构造时一次性加载资源、分配本实例工作区；有效的查询、初始化和数值调用不分配内存、不读 JSON 或资源文件。并行运行使用不同实例，不能同时调用同一实例。公开头文件不暴露 CasADi 或资源适配器类型。`examples/smoke.cpp` 展示资源构造、显式初始化和一步调用；重新导出工程后才能使用这些新增 C++ 接口。

### C++ 可变时长流

一拍内需要分段推进连续状态时，用 `flow` 传入秒数，而不是改变模型的固定 `dt`：

```cpp
std::array<double, Model::N_X> x_flow{};
model.flow(t, x, xd, u, p, 0.0037, x_flow);
```

`flow` 按所选积分器执行一次指定时长的推进，保持 `xd/u/p`，只返回新连续状态；不求观测、effects 或离散更新，不自动按 `dt` 拆分。非零流在段末应用模型约束。时长为零严格复制 x，不做归一化或约束投影；负数、NaN、正负无穷在执行前抛出 `std::invalid_argument`。长度检查也发生在执行前，失败时输出不变。

`continuous` 在当前时刻返回导数和离散更新候选，`constrain` 只投影状态，`observe` 仅求当前观测；`discrete` 仍固定推进 `settings().dt`，按规则合并离散候选，输出使用端点新 x 和提交前的旧 xd。通过 `execution().entry("observe").available` 检查纯观测能力；未交付的入口不生成方法，不能回退到完整求值。PX4 的共享模型包装具有相同接口，模块调度仍由你的主循环负责。

目标格式为 TargetProgram v5、SourceProject v3，执行契约版本为 1。只接受当前格式；格式不符时从模型声明重新 prepare 和生成。

### 保存、搬迁并恢复工程

把 `SourceProject` 交给 `artifacts.save` 可以再交付一份完整工程。它保留相对目录，只复制生成库存内的文件，不收集后续构建的 `build/install/log`。移动整个保存目录后，用 `artifacts.read_project(新目录)` 恢复，再在该目录运行 CMake。

<<< @/../packages/fly_ruler/examples/core/artifacts.py#project-restoration

`project.program` 提供模型设置、布局、初始化和分析；`project.description` 提供实际工程名、库目标、构建要求、资源方式、入口契约与生成决策。恢复不重新生成源码、不启动构建，也不要求原 Python 算子提供者；从模型再生成另一种工程仍需满足生成依赖。JSON 中通过 `flyruler_model.json.settings.dt` 读取步长，设置只放在 `settings` 内。修改库存源码后应将它作为自己的工程维护，原清单会报告文件不一致。

### 从保存的 CasADi 目标继续导出

要复用保存图，传入目标程序，而不是先取回模型程序再重新生成：

```python
from fly_ruler_core import runtime

from fly_ruler_core import artifacts, projects, targets

model = runtime.bind("saved-casadi")
project = projects.export(
    model.target_program,
    target=targets.CppTarget(project_name="plant"),
    output_dir="build/plant",
)
```

仅 CasADi `TargetProgram` 可以直接复用保存函数图。选中图没有活资源，且没有元素数大于零的固定 literal 载荷时，导出不重新解析表达式，也不要求原算子提供者。存在这些载荷时，native 资源绑定需要重新 lowering，仍须注册匹配提供者并满足 `codegen` 能力。native `TargetProgram` 不属于这条图复用入口。图复用保留原生成选项和模型闭包；不能生成 C 的实际外部函数仍由 CasADi 发射器报错。

同一模型、工程名和目标选项导出到新目录时可以命中原工程缓存；改变交付目录不会重新生成 C。`output_dir` 和 `build_hint` 从当前位置派生，README 使用相对命令，不保存原导出目录。目录已有内容时，显式用 `overwrite=True` 替换；不要为了避开旧文件而随意更改工程名。

## 生成器读什么

生成从 `ModelProgram` 读取计划、模型设置、规范布局与独立资产；已有 CasADi 目标可提供保存图。生成器只交付文件草稿，产物层发布为 `TargetProgram` 或 `SourceProject`。只有 `runtime.bind` 创建执行函数与工作区；`model.target_program` 和 `model.program` 只是返回已有引用，不反向保存或重新编译。生成源码通过 `model.artifact.file(ArtifactFile.BACKEND_SOURCE)` 定位，`ResourceMap` 是固定资源映射，不承载运行对象。

并非所有内建操作都适用于每个后端。例如 CasADi SX 不支持 `stop_gradient`；能力错误带有 `code`、`backend`、`operation`、`path` 与 `reason`：

<<< @/../packages/fly_ruler/examples/core/artifacts.py#05-codegen-3

## 将用户算子导出为 C

包含 `fr.math.call` 的模型沿用上述 native、C++ 与 PX4 出口。首次从模型程序生成时，先注册等价的 CasADi 符号实现并声明 `codegen` 能力；生成 C 时展开该符号实现，不保留 Python 回调。保存的 CasADi 目标可按上面的图复用条件继续导出；需要资源或 literal 重新 lowering 时仍检查原提供者。JAX 的自定义导数规则由 JAX 提供者执行，不自动转换为 CasADi 导数。定义、注册与加载的完整流程见[用户算子与自定义导数](08-operators.md)。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| native/批量转换失败 | 本机缺 C++ 工具链；示例用 `--native` 才会真正构建 |
| Windows 删除 native 缓存报 Access denied | `.pyd` 仍被 Python 进程加载；先结束持有扩展的进程，再清理缓存。仅 `del model` 不保证 DLL 卸载 |
| 批量输入形状不对 | 批量视图的每个量都多一维：状态用 `(batch_size, dim)` 构造，输入同理 |
| 工程导出后构建报错 | 先看 `build_hint`；C++ 用 CMake，PX4 需要在 PX4 checkout 里 `make` |
| 找不到生成的文件 | 读 `artifact.files`，不要靠猜目录结构 |
| 导出的东西是旧的 | `artifact.cache_hit` 为真时说明复用了缓存；改声明或换工程名后重编 |
| `BackendCapabilityError` | 目标后端不支持某个内建操作，按 `reason` 与 `path` 定位 |
| `OperatorError` | 根据算子 ID、节点路径和能力，检查显式注册、后端实现及修订 |
| 想在 native 里用 CasADi 类型 | native 产物收宿主 NumPy 数组，跨类型先用 `model.to_numpy(...)` |

## 这一章用到的 API

- [后端与目标](/api/core/targets)：`DenormalMode`、`NativeBuildOptions`、`NativeTarget`、`NativeBatchTarget`、`CppTarget`、`Px4Target`
- [编译产物](/api/core/artifacts/index)：`save`、`open`、`read_program`、`read_target`、`read_project` 与 artifact 元数据
- [代码生成接口](/api/core/codegen/index)：`ResourceMap`、`BackendCapabilityError`
- [运行期与变量视图](/api/core/runtime/index)：`NativeModel`、`BatchModel`、`BatchVariableView`
- [算子契约](/api/core/model/operators)：`OperatorDefinition`、`TensorSpec`、`AttributeSpec`；[提供者](/api/core/operators/)：`BackendImplementation`、`register`
- [后端实现](/api/core/backends)、[生成协议](/api/core/codegen/protocols)与[执行协议](/api/core/runtime/protocols)：内建后端与自定义后端边界

### 同进程多个模型与实例

不同工程的公共头可在同一翻译单元包含，各自的模型与支持类型位于 `flyruler::generated::p_<工程key>`。C 内核、资源加载器、vendor 定义和嵌入资源符号同样具有身份前缀；同名、同布局的不同数学模型不会互相覆盖。每个工程在一个 CMake 构建中只添加一次，同一库可构造任意多个实例。

实例拥有独立的计算工作区；应用拥有 `x/xd/u/p` 和时间。不同实例可并行调用，同一实例应串行调用；并行实例也不能共享可写输出缓冲。固定资源在构造后只读，外置资源的加载失败不影响其他已构造实例。销毁一个实例不改变其他实例的状态。大型模型宜在堆上分配，避免工作区占用线程栈。
