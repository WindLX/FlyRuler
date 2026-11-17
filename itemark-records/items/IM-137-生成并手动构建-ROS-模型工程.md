---
id: IM-137
kind: work
group: workspace
title: 生成并手动构建 ROS 模型工程
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-133
depends_on: ''
---

## 目标

实现首版规格中第 01 个纵向切片：生成并手动构建 ROS 模型工程。完整行为以 packages/fly_ruler_ros2/docs/spec.md 为准。

## 验收

- [ ] 保留现有 core/native 数值与路径契约；真实 colcon 识别 ament_cmake 包、构建库并安装 ament index；CLI 从 core artifact 生成同样工程。
- [ ] 对应 SDK/CLI 或 ROS 公共接口验收通过，更新 examples 与 docs；配置搭建按教程手工验收，不机械添加 TDD。
- [ ] 明确区分 green、待实现 red 与环境未满足；不以 skip/xfail 代替验收。

## 依赖

父事项：IM-133。阻塞项：无，可开始。依赖按真实交付前置，不因文档排列增加依赖。

## 测试与教程

测试组：project ros2。教程：packages/fly_ruler_ros2/docs/tutorials/01-generate-and-colcon.md。入口和选择器见教程；一次只实现其中一个 red 行为再进入下一行为。

## 实现练习

用户编写业务代码，助手提供测试与讲解；完成后按规范/规格两轴评审。不创建分支、提交或推送。

## 进展

按用户建议将现有generate_project实现从project.py迁入delivery.py，与build/deploy/deliver统一公开入口；删除旧模块，包顶层直接导出同一函数。测试/示例/文档路径与导入同步，core延后至调用生成时加载，未改变用户路径/导出业务逻辑。project12passed、静态check、57项收集通过；关闭site-packages可导入delivery/client且未加载core。
- 2026-11-10：用户确认从CLI开始第一轮。新增tests/project/test_cli_native.py::test_cli_generates_buildable_native_from_saved_core_model，以真实core保存模型、CliRunner命令入口和CMake库构建验收成功路径；实际red为退出码2、No such command project，尚未执行后续生成和CMake断言。业务cli.py保持由用户实现。docs/python-tools.md补调用链与练习。just check通过；既有project回归12 passed，新CLI用例明确待实现，不计green。
- 2026-11-10：根just check-docs中文档构建、格式、链接、prose、API/docstring门禁通过，最终api-drift失败：gtm/components/aero.md与GTM源码不一致；该项不涉及本轮ROS2测试/练习改动，未重生成GTM文档。
- 2026-11-10：用户决定移除CLI的artifact_dir并自行完成业务改动。本轮同步tests/project/test_cli_native.py与tests/ros2/test_cli_generation.py命令参数，测试切换真实临时cwd以隔离core默认缓存；同步docs/interfaces.md和docs/python-tools.md，保留Python SDK自定义Compiler能力。CLI窄测试1 passed，project完整13 passed，just check通过，实际fr_ros2 project generate --help不再包含artifact-dir。未运行ROS/Docker组，未修改用户cli.py/delivery.py。发现用户将core导入移到cli.py和delivery.py顶层，破坏既定按需加载约定，待用户移回调用函数内；本轮成功路径green不代表无core基础安装已验收。
- 2026-11-10：本轮根just check-docs构建、格式、链接、prose及API/docstring检查通过；最终仍因既有gtm/components/aero.md API漂移失败，未修改GTM文档。
- 2026-11-10：用户决定当前默认加载core，不再要求本轮恢复函数内按需导入；无core轻量观测安装的依赖拆分留到对应发行切片再处理。下一阶段先讨论并由用户手工搭建具体C++ ROS2模型包，亲自完成构建、安装和节点运行，再据实提炼通用runtime与工程模板；助手不预写节点实现。
- 2026-11-10：按用户要求修复root文档漂移：通过docs/just api重新生成，仅docs/api/gtm/components/aero.md两处源码行号更新（572→571、638→637）；根just check-docs完整通过，API漂移解除。
- 2026-11-10：用户授权增强开发Dockerfile并提供Compose。新增dev服务与start-dev/shell-dev/stop-dev入口，独立fr-ros2-workspace:jazzy镜像，读写挂载整个ROS2子仓、匹配宿主UID/GID、交互Bash加载Jazzy及已有overlay，不自动启动模型或开放设备权限。已通过compose config，正在真实构建镜像并准备验证挂载/用户/ROS工具。
- 2026-11-10：Docker/Compose配置交付完成：真实构建fr-ros2-workspace:jazzy成功；just start-dev/stop-dev/start-dev实际通过，dev容器保持运行供用户使用。容器交互Bash自动获得Jazzy，ros2 pkg prefix rclcpp通过，colcon list识别first_order_node_model为ros.ament_cmake，挂载目录创建文件实测owner1000:1000并删除测试文件。未编译或启动用户节点。Compose配置、Markdown/YAML格式、git diff --check、uv lock --check、根just check-docs与Python wheel/sdist构建通过；sdist包含Dockerfile和docker-compose.yml。配置和用法已写README及docs/cpp-ros2-layout.md。
- 2026-11-10：用户完成native单步节点后授权配置C++格式化。新增.clang-format（LLVM/4空格/100列/Allman），保留VSCode既有IntelliSense配置并增加C++保存格式化与/usr/bin/clang-format，Dockerfile加入clang-format；为不重建正在使用的容器，已在当前dev容器实际安装clang-format18，后续镜像按Dockerfile重建。新增显式just fmt-cpp，格式化ros2_ws/src手写C++并剪枝native，不改变原Python fmt前置。已执行格式化及clang-format --dry-run --Werror通过，节点只改格式；真实colcon构建成功，以native_step_check独立节点名运行得到x_next/y=2.019900332500，timer10次后自动退出。根just check-docs、README/VSCode设置格式与git diff --check通过。后续用户将一次discrete调用移入20ms timer、每步提交状态并推进模型时间，助手继续讲解不代写逻辑。
- 2026-11-11：复核用户实现的20ms native循环：真实colcon构建成功，以native_loop_check独立节点名运行10次后正常退出，第10步x_next/y=2.190325163913，与解析解约2.190325163928一致。发现simulation_time捕获后从未增加，discrete每次t仍为0；当前一阶自治模型掩盖该问题。日志Time实际是steady经过时间而非模型时间。x/xd在下一回调的间隔统计else分支才提交，导致第10次结束时x仍是第9步，建议移到每次discrete成功后统一提交并增加dt，区分wall_elapsed与sim_time。业务未修改；先由用户修正状态/时间语义，再进入LifecycleNode管理的学习切片。
2026-11-16：根据用户要求，以ROS2独立环境中正式PyPI core0.3.1重新准备一阶模型dt=0.02、rk4并导出CppTarget(project_name=first_order_node_model)至packages/fly_ruler_ros2/build/first_order_v031，不覆盖手写ros2_ws工程。实际flyruler_model.json.settings为{dt:0.02,integrator:rk4,so3_integrator:rkmk}；include/flyruler_model.hpp仍仅暴露维度和执行函数，没有settings或DT访问接口。此前“元数据已导出”只完成JSON交付，不能等同C++类可直接读取。下一步先讨论并补core只读设置访问，不先推进publisher。
- 2026-11-16：新 native 学习工程已重生成（原目录备份 build/im317/native-before），设置/布局/初值/flow 的独立 C++ 消费通过。已有容器隔离 colcon 构建失败于用户 model_node.cpp:46 的 rclcpp::Qos，应为 QoS；节点仍由用户修改。同时按 docs/cpp-ros2-layout.md 手写学习包章节迁移 settings().dt、LoadDefaults/initialize 和仿真时间捕获。当前未做节点运行验收；详见 IM-317。
2026-11-17：用户授权后已更新手写ws与native（IM-317），当前默认workspace实际colcon成功；dt=.02来自生成设置，10步后sim_time=.2、x=y=2.190325163913并正常退出。旧native/节点源码保留于build/learning-v032-backup；未改package.xml/CMake目标命名或加入新publisher行为。
2026-11-17：用户自行实现Float64 publisher发布y，并确认通过ros2 topic echo收到消息（用户运行反馈，助手本轮未重复执行）。当前源码500次退出条件仍对应Reached 10 ticks日志，后续类封装时同步文案。下一学习顺序：普通Node类封装保持行为→订阅输入与零阶保持→标准LifecycleNode管理，不一次引入通用模板/并发调度。
2026-11-17：复核用户完成的ModelNode类，复用现有Jazzy容器实际colcon构建通过；class_review_check隔离节点实际500次回调连续、正常退出0，证据/tmp/fr-modelnode-class-review.log。结构与所有权正确；now采样位于求值/发布后，测的是完成到完成的间隔，绝对topic名与固定hello_world/全局shutdown不适合最终组合节点，start_time_当前未使用。本轮仅审查不改实现。正在讨论初始化、生命周期与可配置VariableSpace发布设计，新增建议尚未替换正式接口。

## 当前下一步

先由用户将现有手写节点封装为普通ModelNode类：成员持有模型、缓冲、仿真时间与ROS句柄，timer使用[this]调用on_timer，保留当前步进/发布语义。随后接入command订阅；最终迁入既定LifecycleNode（IM-139）并验证停用保留状态、重激活不补跑、cleanup/configure重置。完整自动生成ROS工程验收仍保留原范围；不提交ROS2。
