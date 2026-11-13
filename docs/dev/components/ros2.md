# FlyRuler ROS 2 开发入口

ROS 2 是实验性独立源码工程，不随 `fly-ruler` wheel 或当前正式发行附件分发。

`packages/fly_ruler_ros2` 装配 core 导出的 native 工程，使用自己的 Python 环境、justfile 和测试分组。`generate_project` 消费 ModelProgram 或 TargetProgram，通过 core `projects.export` 与 CppTarget 生成 native 工程；CLI 通过公开 reader 识别产物：CasADi target-program 用 `runtime.bind(path).target_program` 保留已保存图并直接导出，其他输入调用 `artifacts._read_program(path)`。SDK 不维护另一套数值执行实现，图复用与重新 lowering 的条件由 core 决定。用法见 [用户入口](../../guide/components/ros2.md)。

进入子仓执行 `just --list`，再按改动运行 `just check`、`just test-project`。真实 ROS 包识别/安装使用显式 `just test-ros2 fr-ros2-dev:jazzy`，其他验收组用 `just test-stage GROUP`。运行这些组需满足对应工具链/设备条件。

开发教学、SDK 返回类型、ROS 消息、HTTP 只读边界和交付阶段以子仓 [接口契约](https://github.com/WindLX/fly_ruler_ros2/blob/main/docs/interfaces.md) 与 [教程](https://github.com/WindLX/fly_ruler_ros2/blob/main/docs/tutorials/README.md) 为源。源码中交付/client 骨架用于学习者实现，不作为已经可调用的业务能力。

测试通过已确认公开接口验收真实行为：core 模型和 C++ 构建、colcon 产物、标准 ROS 生命周期/参数/topics，以及 HTTP 协议。配置搭建按教程手工验证；模型算法通用能力缺失时扩展 core，运行器只装配模型。发布前还需独立 wheel、无 core/ROS 基础安装和设备组验收，不能把 native 生成测试代替完整节点交付。
