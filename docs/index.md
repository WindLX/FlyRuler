---
layout: home

hero:
  name: FlyRuler
  text: 用 Python 建模，用结果理解系统
  tagline: 声明飞行器与控制系统的方程，编译到 NumPy、CasADi、JAX 或原生目标，在同一套工具链中完成仿真、分析与观察。
  image:
    src: /fly_ruler.svg
    alt: FlyRuler
  actions:
    - theme: brand
      text: 快速上手
      link: /start/
    - theme: alt
      text: 深度指南
      link: /guide/
    - theme: alt
      text: 查看示例
      link: /examples/

features:
  - title: 声明式建模
    details: 用 @fr.block 描述状态、输入、参数与方程，用 @fr.system 组装子系统并连线。维度、连接和符号合法性在编译期检查。
  - title: 多后端编译
    details: 同一份模型可编译到 NumPy、CasADi、JAX 或 C++/PX4 目标，分别满足快速验证、配平线性化、批量计算与实机部署。
  - title: 状态与时序可控
    details: 执行函数不持有内部状态，连续与离散状态的更新顺序明确，方便跨后端逐拍比对与单步调试。
  - title: 自带观察工具
    details: 随包提供 fr-graph（拓扑查看）、Plot（交互绘图）、Recorder/Loader（Parquet 存取）与 fr-docs（离线文档）。
---

## 导航

| 栏目 | 入口 | 内容 |
| --- | --- | --- |
| 核心与标准库 | [深度指南](/guide/) · [API 参考](/api/) | `fly_ruler_core` 声明与编译、`fly_ruler_std` 标准块/分析/记录/绘图 |
| 飞行器模型 | [模型与集成](/guide/handbooks) · [示例中心](/examples/) | 独立模型包 `fr-quad`、`fr-gtm`、`fr-f16` 与 `fr-evtol` |
| 联调与硬件 | [proto 遥测与回放](/guide/components/proto) · [fly_stick 操纵杆](/guide/components/fly_stick) · [ROS 2 模型节点](/guide/components/ros2) | 把仿真接到视景、输入设备或 ROS 2 网络 |
| 术语与排障 | [术语表](/reference/) · [错误与排障](/reference/errors/) | 完整路径、状态时序等核心术语与分阶段报错定位 |
| 源码开发 | [开发者手册](/dev/) | 内核分层、构建命令与测试门禁入口 |

## 代码示例

用 Python 函数声明物理块与连接关系，编译后即可逐步推进：

```python
import fly_ruler_core as fr

@fr.block
def Damper() -> None:
    x = fr.state("x", (1,))
    u = fr.input("u", (1,))
    fr.dynamics({x: -x + 2.0 * u})
    fr.output("y", x)

@fr.system
def Root() -> None:
    u = fr.input("u", (1,))
    damper = Damper("damper")
    u >> damper.u
    fr.export(y=damper.y)

program = fr.compiler.prepare(Root.build("Root"), settings=fr.ModelSettings(dt=0.1))
model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
```

## 安装

需要 **Python 3.12+**，安装 `fly-ruler` 后即可运行建模脚本或启动离线文档：

```bash
python -m pip install "fly-ruler>=0.3.5"
fr-docs
```

::: tip 学习顺序

1. **[快速上手](/start/)**：安装发行包、跑通一阶模型、查看 `Plot` 曲线与 `fr-graph` 拓扑。
2. **[深度指南](/guide/)**：理解声明期与运行期、组合连线、混合状态时序、配平线性化与多后端导出。
3. **[示例中心](/examples/)**：运行四旋翼触地、GTM 配平、F-16 轨迹回读等完整案例。

:::
