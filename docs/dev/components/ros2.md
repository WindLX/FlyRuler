# FlyRuler ROS 2 开发入口

`fly_ruler_ros2` 是独立维护的 ROS 2 工程装配与交付包，使用独立的 `justfile`、Python `.venv` 与测试分组（不随 `fly-ruler` 主 wheel 分发）。

## 章节导览

| 章节 | 内容 |
| --- | --- |
| [架构与源码分层](ros2/01-architecture.md) | Python 交付层、模板、C++ `fly_ruler_ros2_runtime` 与 `SourceProject` 装配契约 |
| [实时准入与验证](ros2/02-realtime-and-verification.md) | `best_effort` / `rt_required` 实时准入检查、`just check` 与 `just test <group>` 测试矩阵 |
| [fr_quad HITL 台架](ros2-hitl.md) | 四旋翼硬件在环（HITL）实时台架设计 |

## 相关页面

- [ROS 2 用户手册](../../guide/components/ros2.md) · [ROS 2 API 参考](../../api/ros2/index.md) · [子仓 README](https://github.com/WindLX/fly_ruler_ros2)
