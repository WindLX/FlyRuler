---
id: IM-293
kind: work
group: core
title: 统一native构建的CMake配置参数入口
status: todo
completion_note: ''
completion_evidence: ''
depends_on:
- IM-288
---

## 目标

统一 native 构建的 CMake configure 参数入口，允许用户在 NativeBuildOptions.cmake_args 中传入有序 argv；NativeTarget 与 NativeBatchTarget 共用该能力。实现前先由 IM-288 将工具链探测与 CMake 执行归入 compiler/_native.py，不在 codegen/casadi/builder.py 继续扩展编排。

本事项是独立功能，不扩大 IM-283 的六阶段重构完成条件。当前仅完成需求分析和候选设计，未经后续授权不开始实现。

## 现状与需求缺口

NativeBuildOptions 已有 generator 与 cmake_defines，普通 -DKEY=VALUE 已可传递；缺口不是没有 CMake 自定义，而是不能统一表达有序 configure argv、带类型的 -D、-A/-T、初始缓存脚本及诊断选项。现有构建器分别拼装生成器、defines、内部参数与 Windows 默认架构；native_toolchain_info 又独立推导工具链，新增原始参数后必须避免身份计算与实际执行各解释一遍且结果不同。

## 推荐接口（待实施）

- NativeBuildOptions 增加且最终统一使用 cmake_args: tuple[str, ...] = ()，表示 CMake configure 命令的用户参数序列。
- 删除 generator、cmake_defines 这两条重复输入路径；同步直接调用者、示例、文档，不留兼容 shim。示例：NativeBuildOptions(cmake_args=("-G", "Ninja", "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON", "-DCMAKE_CXX_FLAGS_RELEASE=-O3 -DNDEBUG"))。
- 不在 NativeTarget 和 NativeBatchTarget 各复制一份 cmake_args；两者通过 build 组合共享选项。
- 目标已有 build_type 保留为唯一语义设置：它协调 configure 的构建类型与 build 的 --config；不允许再通过原始参数设置第二份冲突的构建类型。是否把 build_type 归入 build 的字段位置，仅在目标请求整体设计确有需要时调整，不作为此功能的额外目标。
- OperationContext.parallel_jobs/build_verbose/stream_output 保持操作控制，不搬进目标配置。暂不新增 build_args、安装接口、通用命令执行器或 CMake presets 平台。

## 参数含义与冲突规则

“任意”指不为每个普通 configure 选项增加 Python 字段，不是代理 cmake 的所有子命令。配置与构建是不同阶段；-P、-E、--build、--install、--workflow、帮助/版本等转移或结束操作的模式不属于该入口，源/构建目录也不由调用者改写。

- 保持 argv 元素和顺序，不排序、不按 shell 字符串再次分词；用 subprocess 参数列表执行。含空格的 flags、路径和分号列表必须原样作为对应 argv 元素传入。
- 源目录、构建目录、加载该 Python 扩展所需解释器、产物输出位置及目标 build_type 由 FlyRuler 拥有。检测其直接覆盖或冲突时明确报错，不靠“最后一个参数获胜”静默改变语义。
- -G/-A/-T、-D 的紧凑与分离写法、--toolchain/-DCMAKE_TOOLCHAIN_FILE 等会影响现有工具链推导的选项，统一解析其必要语义。无需复刻 CMake 全部参数语法或维护全部参数白名单；其余 configure 参数交给 CMake 校验。
- Windows 默认 -A x64 仅在生成器适用且用户未给出平台时补入；用户指定生成器/平台/工具集不能再被硬编码默认覆盖。
- 显式参数优先于对应环境默认；重复的用户参数遵循 CMake 的顺序语义，但库自有控制项不能重复注入。
- -C 是可执行 CMake 脚本，不是数据文件；该接口不把用户脚本视为受限沙箱，也不承诺通过 argv 校验控制脚本里的任意行为。

## 架构、身份与保存

遵循 docs/dev/components/core/19-system-architecture.md：targets 只描述构建请求，compiler 负责解析有效配置、工具链和执行，codegen 只生成工程内容，artifacts 保存事实及文件闭包，runtime 不解释参数或重新 configure。

compiler 使用同一份规范化构建输入进行身份计算与命令执行，避免两个相互漂移的 parser；不强制增加通用包装对象层。记录请求 argv 与最终有效 configure/build 配置，明确区分用户输入和库注入值。

- argv 的内容和顺序参与目标身份；在身份计算前固定相对路径的解释基准，并将实际使用的路径显式传给 CMake。路径转换由 compiler 处理，不交给 artifact codec 重解释。
- 识别用户通过参数指定的编译器、生成器、平台、工具集和工具链；工具链探测必须使用实际选择，不再记录默认 cc/c++ 却执行另一编译器。
- 对已明确引用的 toolchain 与 -C 文件记录路径和内容身份；已知影响构建的环境输入仍记录。不能声称能够自动穷尽 CMake 脚本包含文件、外部库或所有环境变量；未纳入身份的外部依赖变化仍需显式 refresh。本轮不开发递归 CMake 依赖扫描器。
- 并发数、流式日志和详细程度不改变数学产物身份；诊断参数是否区分缓存须给出一致规则，首版采用完整 argv 进入身份的简单规则。
- 保存的目标只从执行事实加载，不恢复 NativeBuildOptions 请求、不运行 CMake。源码工程导出仍不替用户执行构建；本事项不顺带增加 CppTarget/Px4Target 的自动构建能力。

## 验收

- Linux 实际构建 NativeTarget 和 NativeBatchTarget 并执行；可通过用户 -D 控制一个影响实际编译的选项，结果与参考数值一致。
- 真实编译 fixture 用编译宏或编译器检查验证参数到达构建过程；不以检查配置文本、命令字符串或目录拼写代替行为验收。
- 含空格的参数/路径、有序 -D 与 -C 的作用、适用时 -G/-A/-T 的有效选择得到行为验证；Windows 在可用环境增加对应原生构建验收，不为本功能要求虚拟机。
- 改变影响构建的 argv 或明确跟踪的文件内容不能误命中；相同输入可复用，库的默认值与显式用户参数不能互相覆盖而造成身份/执行不一致。
- 改 parallel_jobs/build_verbose 等操作控制仍能复用相同数值目标；错误参数、直接覆盖自有路径/解释器/构建类型或使用其他 CMake 模式时明确失败，不发布半成品。
- 新进程 read_target→bind 不要求原 configure 参数文件、生成工具或 CMake 可执行程序，已保存的正确二进制能运行。
- 迁移 generator/cmake_defines 的所有真实消费者，更新公开类型、API/用户/开发者文档和受影响的发行验收；不添加配置文本测试或旧路径 shim。

## 当前下一步

仅记录设计，等待用户审阅；在 IM-288 完成工具链职责迁移后再授权实施。实施时先根据真实使用案例确认所需 configure 选项与有效配置记录，再完成接口替换、真实构建验收及直接调用者迁移。

## 依据

- packages/fly_ruler/python/fly_ruler_core/targets.py：NativeBuildOptions、NativeTarget、NativeBatchTarget。
- packages/fly_ruler/python/fly_ruler_core/codegen/casadi/builder.py：native_cmake_defines、native_toolchain_info、_build_native_in_place。
- packages/fly_ruler/python/fly_ruler_core/artifacts/publication.py：现行工具链身份输入。
- docs/dev/components/core/19-system-architecture.md：请求/事实分离、工具链归 compiler 与身份职责。
- https://cmake.org/cmake/help/latest/manual/cmake.1.html：configure 与 build 模式、有序 -D/-C、生成器/平台/工具集与 toolchain。

## 进展

2026-11-13：已查重并完成源码与 CMake 官方命令语义分析，仅建立待办，未实现。
2026-11-13规范整理同步：构建实现当前内部函数已私有化为_native_cmake_defines、_native_toolchain_info、_build_native_module，所属文件仍是codegen/casadi/builder.py；本需求未实施，仍等待IM-288完成工具链归属迁移。
