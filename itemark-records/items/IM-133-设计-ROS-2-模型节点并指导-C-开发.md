---
id: IM-133
kind: work
group: workspace
title: 设计 ROS 2 模型节点并指导 C++ 开发
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

按用户确认的方向移除 RT 服务，将 FlyRuler native 模型封装为标准 ROS 2 节点；Python client/CLI 用于节点管理与配置。开发采取用户主写 C++/ROS 2、助手讲解和评审的方式，不预先代写完整实现。

## 验收

RT 从工作区构建、SDK 分组和正式文档移除，源码与实验结果在工作区外保留；明确模型节点消息、管理接口与生命周期；按小型可运行任务逐步验证 C++ 模型执行、ROS 2 封装与本机闭环。

## 当前下一步

本轮只形成正式设计与[[IM-246]]重构分解，等待用户独立授权开始实现。core重构由IM-246管理，不再在ROS父事项重复维护状态。用户手写ROS2 case仍归[[IM-137]]；它不被core设计文档交付等同完成或自动暂停。

## 进展

用户允许删除 fly_ruler_rt，要求保留 Python 管理 client/CLI，并希望自己动手学习 C++ 工程与 ROS 2。RT 原目录和文档已移动至工作区外 $CODEX_HOME/archives/fly_ruler_rt-2026-10-09-1tc9y6ws；根级构建和文档接入点已清理。旧 IM-130/131/132 已废弃并保留历史。ROS 2 管理路线和消息接口仍在讨论，没有新节点实现。
用户同意管理 client/CLI 依赖 ROS 2：Python 使用 rclpy，CLI 继续以 Typer 封装，首版统一使用 ROS 2 通信而不保留 HTTP 管理服务。RT 移除后根 just check-docs 与 git diff --check 通过，SDK recipe dry-run 不再包含 RT；Itemark check 通过，仅有原有 IM-104/105/106/107 废弃依赖警告。教学目录更新用户主写代码的工作方式，并新增模型数组到 ROS 消息的具体示例课。
用户要求先整理 Python 外围工具、配置、README/AGENTS 和 justfile，并由助手提供测试、用户完成实现；同时明确必须复用 core、禁止双写模型能力。已确认第一条 seam 为 generate_project(model, *, output_dir, package_name) -> Path，native/ 使用 core CppTarget 工程，测试真实 CMake 链接并验证 x=2/u=2/dt=0.125 得到 2.25。已整理独立环境与发包配置、基础 CLI 和文档，旧 RT 草稿在工作区外保存；generate_project 保留占位。just setup ../fly_ruler、check、build、CLI 帮助、version、uv lock --check 均通过；第一条测试如预期因 NotImplementedError 失败，core 既有 C++ build/smoke 回归通过。未预写其他 seam 的测试，也未代写工程生成业务逻辑。
用户指出 generate_project 需要接受 Compiler 实例；接口改为 generate_project(model, compiler, output_dir, package_name)。先修改已确认测试传入 compiler，在旧签名下观察到 unexpected keyword argument 的 red；用户随后自行更新实现，删除内部硬编码 CompilerSpec。助手保留实现并同步注释、README 和使用示例，澄清模型数值设置来自 model、导出上下文来自 compiler。just check 与真实 CMake 一步测试均通过，第一轮进入 green。
用户要求规划 C++ 配置、ROS 2 干净安装与文件布局，并自己执行。只读确认 Arch 宿主机 Docker 29.8.2 daemon 可用，当前无 ROS 镜像；未拉取镜像、安装 ROS 或修改设备。基于 ROS/Docker/Python 官方资料新增 docs/cpp-ros2-layout.md 与第 3 节教学 HTML，推荐 Jazzy/Noble 容器和容器系统 Python；源码布局包含 Python 工具/模板、独立 ROS interfaces/runtime 包和生成模型包。用户另确认包名严格 ASCII 规则、非空根目录默认拒绝、overwrite=True 只替换 native/、parents 与 Path.mkdir 一致。先添加无效包名行为并观察 red，用户实现后 5 个参数用例进入 green；再添加非空输出不修改用户文件测试并观察 red。用户随后改用 re.match 导致连字符用例回归；最新测试运行为 4 passed/3 failed，分别是 parents 语义、包名部分匹配、非空根目录未拒绝。新增测试 lint/format/mypy 通过，未代写这些业务修复。
本轮按规范与接口契约两轴评审：现有 native 导出复用 core，无重复实现；发现相对路径比较、已有空目录拒绝、Docker exec 形式 CMD 和 Compiler 职责注释问题。原有 7 场景与 just check 通过。用户确认相对路径切片后，助手添加 tests/test_project_constraints.py::test_relative_output_generates_project_and_returns_absolute_path，首次因 AssertionError 进入 red；用户随后在断言两侧调用 resolve，自行修复。最新窄测试通过，完整 just test 为 8 passed，just check 通过；未代写业务修复。新增第 4 节路径/TDD 教学 HTML 并渲染检查；docs/python-tools.md 与 docs/cpp-ros2-layout.md 补充路径契约、run/exec 环境初始化及 wheel/管理镜像依赖说明。只读确认 ROS 镜像已由用户安装，Dockerfile CMD 仍需用户修正；未启动或重建容器。根 just check-docs 通过。根 git diff --check 发现用户现有 pyproject.toml 的四处行尾空白，未改动该文件；子仓已跟踪文件 diff --check 通过。
用户已修复已有空目录拒绝行为并改正 Dockerfile CMD，要求整理测试并进入 ROS 包切片。助手将原测试归到 tests/project/test_generation.py 与 test_native.py，共用真实 core fixture 移至 tests/conftest.py；新增已有空目录成功回归已 green，默认 just test 为 9 passed。新增公开 test-project 可筛选行为，test-ros2 显式使用已有 Jazzy 镜像，默认 pytest 分组排除 ROS 环境测试。用户确认下一切片仅验收 generate_project 生成的 ament_cmake 包被 colcon 识别、构建和安装，不提前要求 executable/messages/lifecycle。新增 tests/ros2/test_colcon.py，并在临时容器中实际观察 red：colcon 仅发现 /model/native 下的 colcon_model_model (cmake)，缺少外层 ROS 包；后续构建安装断言尚未执行。只读挂载临时源码、禁用容器网络并显式调用 ROS entrypoint，未修改开发容器或代写生成器业务。just check、子仓 README/docs 的 Prettier 检查通过，AGENTS 测试索引同步且为 22 行。补充 colcon/ament 教学步骤与第 5 节 HTML，评审 rclpy/容器/SSH/rosbridge/专用管理 API 取舍，未改变既定通信方案。本机现有镜像一次进程峰值 RSS 观测为 baseline 14184 KiB、rclpy import 22032 KiB、空节点创建 66220 KiB；不是常驻内存或周期性能基准。
本轮根 just check-docs 通过；第 5 节 HTML 已渲染并检查布局。生成器业务仍由用户实现，ROS red 停在包识别阶段。
用户要求先整体澄清需求，再按 grill-with-docs/to-spec/to-tickets/TDD/code-review 形成规格、工作切片与学习式实现。明确产品是可从 Python 和 CLI 使用的工程生成、编译、部署工具，并探索专用 HTTP 管理 client；生成、编译、部署需可独立执行或组合。新增工程完整性要求：justfile、scripts、examples、docs 不缺项。用户限定 subagent 仅 command/deepseek、qwen、luna6 high；已停止此前其他模型的只读探索并改用 command-code/deepseek-deepseek-v4.1-flash high。当前访谈第一轮待确认 pip/HTTP 安装目标、部署与进程启动边界、跨架构模拟构建接受度；尚未决定 HTTP 架构或新 API，未增业务实现或测试。规格保存正式 docs，tickets 使用本工作区已有 Itemark，避免并行工作状态系统。
用户确认管理 client 采用 pip + 专用 HTTP，部署与节点进程启停独立；随后了解 Docker 也能封装真正交叉工具链后，明确首版改为 Docker 交叉编译，取代此前 ARM64 模拟构建选择。本机原生构建保留。已将确认边界写入子仓 CONTEXT、HTTP/ROS 职责 ADR 与 Docker 交叉工具链 ADR，并同步 README/Python 工具文档；目标系统/ROS 支持矩阵、sysroot 与产物格式、HTTP 操作范围和进程布局仍待确认。新增工程完整性要求覆盖 justfile/scripts/examples/docs；未新增测试或业务实现。
第二轮已确认：HTTP 与模型节点同一进程，HTTP/ROS 回调和模型周期分别执行；进程退出后通过本机/SSH 启动，不设额外常驻管理 daemon。Python 基础安装提供轻量 HTTP client/CLI，生成功能通过 export 额外依赖复用 core。目标 Ubuntu24.04/Jazzy x86_64/ARM64 原生运行，Pi OS 64 位采用匹配的 Ubuntu ROS 容器，设备环境准备与模型部署分开。允许同设备多个独立命名实例，每进程一个模型，各自 ROS namespace/HTTP 地址。保留内建按 run 记录实际输入、状态/输出、参数生效位置及周期诊断，并获取/转换结果。Luna high 只读 SSH 查询 rsp3 得到 Debian13 trixie/aarch64，未找到 docker 命令或 /opt/ros；不能仅凭 os-release 确认是 Raspberry Pi OS，未修改远端。新增 docs/ros2-overview.md 解释 colcon/ament/manifest/Node/client library/rosbridge，更新旧 rclpy 管理文档指向已接受的 HTTP 决策。当前访谈待确认通用/具名 ROS 消息、进程上线后 run 入口、验收顺序，未新增实现或测试。
继续确认：首版通用数值 ROS 消息使用 core 导出布局解释顺序/单位/形状；进程启动后接口在线、模型空闲，显式创建 debug/realtime run，初始化 READY；沿用模式不可切换、Realtime 禁止单步、reset 新 UUID/对象。验收按小模型、GTM500Hz/100Hz、后续PX4顺序。进程选项用 CLI/ROS参数及标准launch组合，run直接传参数，不要求experiment/TOML。Debug step经HTTP携带输入，Realtime活跃输入只走ROS。运行中查询状态/诊断，终止后下载完整记录报告并导出Parquet元数据。用户确认高层交付/进程管理、NodeClient与DebugRun/RealtimeRun、结果导出作为测试边界，CLI仅包装；Python同步带超时，C++HTTP异步。用户指出进程应由ROS管理，已解释ROSlaunch与后台服务托管两层区别，systemd自动托管尚未接受；正在确认以标准launch为入口、后台托管是否首版可选。
已生成正式 docs/spec.md 草案，含问题、方案、41条用户故事、已确认职责/生命周期/交付与测试边界及首版排除范围。候选15个纵向切片写在本 work 供用户评审，未发布为子 work；ROS launch 后台托管问题仍在澄清。不新建第二套工作状态或自动生成全部 red 测试。
正式 spec 草案、CONTEXT 与两份 ADR 已写入，README/AGENTS导航同步；新增 IM-134 已接受架构事实、IM-135部署术语、IM-136命名实例术语。根 just check-docs 与子仓文档 Prettier 检查通过。用户已确认测试边界和同步 Python SDK；ROSlaunch后台托管范围、整体规格与15切片粒度正在最后评审，尚未发布子 work 或新增测试。
用户审查指出运行管理托管ROS而非RT框架，明确接受标准LifecycleNode，首版删去DebugRun/RealtimeRun、run_id、step/reset和自定义报告；HTTP只读，所有修改走ROS；按需使用ros2 bag，raw/Parquet/records写入和获取不实现，bag→records离线adapter及ROS→Proto在线adapter后续评估。已全面重写首版规格中用户故事/运行行为/测试范围并同步CONTEXT、ADR0003、README与教学/工具文档；未修改业务或测试。核对官方LifecycleNode示例：普通timer不随生命周期自动停止，模型定时执行与同步仍需实现；executor不保证实时。受用户约束使用command/deepseek high只读核查现有records/Proto用途：records面向模型布局与离线消费，Proto实时协议并自带独立会话parquet存储；未发现现有ROS adapters。旧15项拆分替换为12项候选，不把尚未接受的tickets发布。
本轮文档范围修订完成：README、CONTEXT、原HTTP ADR、新增ADR0003、完整spec、ROS概念与Python/容器工具文档同步去掉run/单步/记录承诺。根 just check-docs 与子仓文档Prettier通过，Itemark check通过（仍有原4条废弃依赖警告）。基础生成/native数值/colcon测试与业务源码未改动；没有按已删除接口加测试。当前12项切片仍为草案，旧15项及其待确认问题已由本次范围修订替代。
用户确认12切片后已录入IM-137至IM-148（均todo），通过原生parent/depends_on设置依赖。已补正式接口契约、12课教程、examples、preflight、just分组、CI模板和公开SDK类型/NotImplemented练习骨架，保留用户生成器业务；测试组project/ros2/client/delivery/runtime/device/release预先提供，实际实现仍逐个red-green。当前已验证project12passed；client协议/CLI、colcon识别、构建/部署骨架、已安装wheel生成路径的red原因明确。runtime尚在缺外层ROS包的前置条件，未执行后续断言；设备、ARM64、GTM、bag性能、完整基础安装和CI未运行，不能报告通过。发现CppTarget model_info只有维度/数值字段，完整layout通过core ArtifactFile.LAYOUT复用，未复制模型描述实现。子仓Ruff/format/严格mypy与测试收集通过；根check-docs通过，SDK分组接入已dry-run。
最终收集57个验收（7组），所有教程-k选择器均验证能选中真实测试；project12passed，子仓check/build/Markdown检查通过，开发环境fr_ros2入口重新安装后help通过（不等价无core基础安装通过）。最后根check-docs再次通过；根git diff --check仍报告用户既有pyproject.toml四处行尾空白，未覆盖这些改动。GTM测试为专用实例有/无bag窗口测量，控制器实际100Hz和完整轨迹分析需设备实测；未执行设备组或CI。
根just check-sdk实际执行通过（包含新增ROS2子仓），不只是dry-run。无分支/提交/推送或远端设备修改。
- 2026-11-11：按用户指定improve-codebase-architecture进行只读上游评估，未实施重构。核实cpp_project的dt仅在JSON，头文件无类型化数值设置；canonical/Python native已有flow但C++工程函数选择、工作区与入口缺失；完整layout、默认向量与部署能力描述未形成C++可消费契约。当前源码反证实验：0.02/rk4模型save→load后用9.0/euler新Compiler导出仍为0.02/rk4，语义未丢失；直接program派生沿原目录，bundle派生使用新artifact_dir，与现有IM-86规则一致。提出部署描述、flow能力、编译/执行配置职责、缓存位置策略4候选，均待用户选择，不记为接受架构。HTML报告/tmp/architecture-review-20261111-111323.html已通过xdg-open打开并用Chromium实际渲染检查。
- 2026-11-11：用户要求四项完整优化设计，仍处方案阶段。本轮补充发现bundle身份错误：artifacts/io.py目前仅由metadata生成bundle key，而project.py把upstream.key作为来源身份。以当前源码构造同名同设置的x_dot=2u/3u模型，分别save/load并导出同名C++工程到共享cache；真实CMake构建运行第一项0.04，第二项期望0.06却cache_hit=True返回0.04，确认错误缓存复用而非仅性能差异。全部实验使用临时目录，未改实现。方案实施优先级须改为先修bundle/project内容身份，再部署描述、flow与导出职责；保留旧调用入口和现有源码分组默认行为，新的显式目录策略单独定义，不保存整个Compiler或引入ROS私有语义。
- 2026-11-11：用户明确允许本轮架构方案采用破坏式重构、不保留兼容入口，并要求清理模型设置/编译设置混杂、产物闭合与独立工具链、工程导出债务。当前仍是设计阶段，不授权直接实施重构。补充核实Graph已有artifact-path→read_topology轻量链路，不应误判为需要构造Compiler；现有Compiler.load也是静态入口。真正无Python binary compiler受Python/CasADi lowering与扩展算子实现约束，完整方案须把数据读取、运行绑定、重新生成分开，列明Rust/C++引擎下沉工作，不把保存manifest当作已经消除Python依赖。
- 2026-11-11：按用户收窄范围，正式设计写入docs/dev/components/core/16-model-artifact-export-design.md，并建立独立core重构父事项IM-246及IM-247至IM-256。撤回无Python引擎、Rust codec提取、native lowering下沉、NativeCode新格式、统一C ABI及求值重命名的本轮安排；api/codegen/integrator/Rust为稳定区。codegen静态dt/flow/defaults模板缺口明确另需授权，不混入本轮完成条件。全部实现任务todo，未开始实现。

## 历史进展

## 候选切片

已确认并录入：IM-137 至 IM-148。各事项的验收、依赖、测试组、教程链接以子 work 为准，不在此维护第二份状态。

## 迁移交接

IM-295文档复核只读发现：packages/fly_ruler_ros2/python/fly_ruler_ros2/cli.py已使用artifacts.read_target/read_program，但仍from fly_ruler_core.model.program import ModelProgram, TargetProgram；当前core中TargetProgram归fly_ruler_core.artifacts。SDK所有者为用户，按此前授权不改ROS2代码；恢复SDK工作时先修复该导入并用新版候选core执行project generate与真实CMake/colcon验收。根用户/开发文档已改为源码实际的read_target路径，不再声称需runtime.bind。
