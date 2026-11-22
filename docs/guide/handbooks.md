# 模型与集成 {#模型与工具手册}

已经能运行一个 FlyRuler 模型，下一步是换一架飞机，还是把模型接到外部系统？从下面选择一本手册。每本手册都有自己的章节目录，顶栏的「模型与集成」可以随时切换手册。

## 外部系统集成 {#生态一览}

| 我要做什么 | 从哪里开始 |
| --- | --- |
| 在控制台看遥测、回放飞行，或让 MSFS 跟随模型 | [proto 手册](components/proto.md)；只看仿真数据可直接[启动独立服务端](components/proto/08-standalone-server.md) |
| 读取 Linux 实体操纵杆，将轴和按键映射为模型输入 | [fly_stick 手册](components/fly_stick.md)；从[枚举设备](components/fly_stick/02-enumerate-devices.md)找到自己的操纵杆 |
| 将模型运行为 ROS 2 节点，通过话题闭环控制并录包 | [ROS 2 手册](components/ros2.md)；从[生成一阶模型源码包](components/ros2/generate.md)开始 |

## 飞行器模型 {#模型}

模型使用 NED 导航系、FRD 机体系、标量在前的四元数 `[w, x, y, z]` 和 SI 单位。需要了解某个型号的输入、构型或适用边界时读手册；只想跑一次并看结果时读[飞行器示例](/examples/#具体飞行器)。

| 模型 | 适合从这里学习 |
| --- | --- |
| [quad · 四旋翼](components/quad.md) | 六自由度动力学、旋翼输入与地面接触 |
| [GTM · 运输机](components/gtm.md) | 全尺寸与缩比构型、工作点配平与线性化 |
| [F-16 · 气动查表模型](components/f16.md) | 状态与操纵量、气动查表和标称轨迹 |
| [eVTOL · 垂直起降模型](components/evtol.md) | 执行机构与刚体骨架，以及调用方应提供的机体合力和合力矩 |

建模与仿真本身从[深度指南](/guide/)开始：看连接关系用 [Graph](/guide/observe/graph)，比较数值曲线用 [Plot](/guide/observe/plot)。查 Python 函数签名请用 [API 参考](/api/)。
