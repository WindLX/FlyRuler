# ROS 2：把模型运行为节点 {#flyruler-ros-2-模型工程与运行}

`fly_ruler_ros2` 将 FlyRuler 模型装配为标准 **ROS 2 Jazzy** 生命周期节点，通过 ROS 话题交换控制输入与状态反馈，并提供轻量的只读 HTTP 观测接口。

```mermaid
flowchart LR
  core["core 模型产物<br/>ModelProgram / SourceProject"] --> gen["1. 生成源码包<br/>generate_project"]
  gen --> build["2. 构建节点<br/>colcon / Docker"]
  build --> cfg["3. 配置激活<br/>initial.toml + lifecycle"]
  cfg --> obs["4. 通信与观测<br/>Topics / ros2 bag / HTTP"]
  build --> dep["5. 跨机部署<br/>本地 / SSH / Docker / ARM64"]
```

## 按手头产物选择起点

| 你当前的状态 | 下一步去哪里 |
| --- | --- |
| 刚写好 Python 模型或已保存的 core 产物 | [从模型生成源码包](ros2/generate.md)：生成含 `package.xml` 与 `native/` 的 ROS 包 |
| 已有生成的 ROS 2 源码包 | [构建并启动节点](ros2/build.md)：编译 `model_node` 并通过 `ros2 launch` 拉起进程 |
| 节点已启动但尚未开始推进 | [配置与激活实例](ros2/configure.md)：编写 `initial.toml` 并执行 `configure` / `activate` |
| 节点正在 `active` 状态运行 | [发送指令、观察与录包](ros2/observe.md)：发送控制指令、录包或用 `fr_ros2` HTTP 查询 |
| 需要交付到目标机或运行多实例 | [部署与多实例](ros2/deploy.md)：搬迁安装树、SSH/容器部署与 `deliver_model` 一键交付 |

## 安装边界

- **生成工程与构建编排**：在宿主机安装 `pip install 'fly-ruler-ros2[export]'`（需要 `fly_ruler_core`，无需本机安装 ROS）。
- **构建与运行节点**：使用匹配的 ROS 2 Jazzy 环境或官方配套容器（无需重新安装 Python 建模环境）。
- **仅查询运行中的节点**：在任意客户端环境安装 `pip install fly-ruler-ros2`，即可使用 `fr_ros2 node` 命令与只读 HTTP 客户端。

::: tip 章节事实源 ROS 2 详细章节正文维护在子仓 `packages/fly_ruler_ros2/docs/`，随仓库一并格式化与校验。:::

## 相关页面

- [交付与客户端 API](/api/ros2/) · [开发者手册](/dev/components/ros2) · [一阶模型示例源码](https://github.com/WindLX/fly_ruler_ros2/tree/main/examples)
