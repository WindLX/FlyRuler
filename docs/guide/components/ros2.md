# FlyRuler ROS 2：模型工程与学习入口

ROS 2 是实验性独立源码工程，不随 `fly-ruler` wheel 或当前正式发行附件分发。

`packages/fly_ruler_ros2` 是独立 Python 工具仓库。生成入口接收 core 的 ModelProgram 或 TargetProgram，把完整 CppTarget 工程导出到 `native/`，返回工程根目录的绝对路径。`native/flyruler_model.json` 与生成代码来自同一 core 描述投影，包含模型设置、完整布局和默认初始化数据；描述还区分再生成需求和运行环境要求，`target` 保存实际 CppTarget 配置；ROS2 不复制序列化。核心模型编译、积分器、C++ wrapper 和变量布局仍由 core 维护。

```python
from pathlib import Path

from fly_ruler_ros2 import generate_project

# program 可为准备后的 ModelProgram，或已恢复 CasADi 实例的 target_program。
project = generate_project(
    program,
    output_dir=Path("build/model_project"),
    package_name="model_node",
    parents=True,
)
```

CLI 使用 `--model <保存产物> --output <目录> --package-name <包名>`。公开 reader 识别为 CasADi target-program 时，CLI 用 `runtime.bind(path).target_program` 保留保存图并直接导出；其他输入用 `artifacts._read_program(path)` 读取模型程序后生成。保存图能否免提供者复用，遵循 core 的[图复用条件](core/05-codegen.md#从保存的-casadi-目标继续导出)；无需原声明脚本或 Compiler 对象。

包名使用小写字母开头，后续允许小写字母、数字和下划线。非空输出目录默认拒绝；overwrite 仅替换 native 内容，保留根目录用户文件。Python 工具使用独立环境，在其目录运行 `just setup ../fly_ruler`。

学习与扩展从子仓的 [12 课教程](https://github.com/WindLX/fly_ruler_ros2/blob/main/docs/tutorials/README.md)、[接口契约](https://github.com/WindLX/fly_ruler_ros2/blob/main/docs/interfaces.md) 和 [规格](https://github.com/WindLX/fly_ruler_ros2/blob/main/docs/spec.md) 开始；本地 checkout 对应文件位于 `packages/fly_ruler_ros2/docs/`。这些文件定义逐项实现的目标，当前 native 生成接口不能直接视为完整 ROS 节点产品。

ROS 层采用标准 LifecycleNode，HTTP 设计为只读观测，运行数据通过标准 ros2 bag 按需记录；模型生成、构建、部署与 launch 分别交付。C++/ROS 基础、Docker、交叉工具链以及 Pi OS 容器环境的动手步骤都在子仓教程中，修改操作通过标准 ROS 工具执行。

[开发入口](../../dev/components/ros2.md) · [core 编译与后端](../concepts/compilation.md)
