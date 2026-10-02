# quad 实现：分层、装配与验证

`fr_quad` 是纯 Python 模型包：它不维护自己的积分器，也不复制六自由度方程，而是用 core 的声明 API 把 std 的标准块、自己的气动与推进块和一份标定表组装成可编译系统。这页给出整体分层与开发导航；块方程、参数校验与验证入口按章展开。

```mermaid
flowchart TB
    subgraph pkg["fr_quad（纯 Python 模型包）"]
        sys["system：QuadSystem 装配、初值构造<br/>合力与比力组装"]
        cfg["config：QuadRotorConfig、load_config<br/>校验、求逆、不确定度范围"]
        blocks["blocks：mass / rotor / sensor / wind<br/>标定表插值、X 型力矩、向量模型"]
    end
    std["fly_ruler_std：RigidBody6DOFQuaternion、ConstantGravity<br/>GroundContact、Recorder"]
    core["fly_ruler_core：声明 DSL、编译与后端 lowering"]
    backend["NumPy / CasADi / JAX / native 上的可执行函数"]
    pkg --> std
    std --> core
    core --> backend
```

## 章节导览

| 章 | 回答的问题 |
| --- | --- |
| [01 装配与语义边界](/dev/components/quad/01-architecture) | `system.py` 里八个块怎么接、合力与比力怎么组装、哪些约定不能破 |
| [02 块方程与参数化](/dev/components/quad/02-blocks-config) | 四个块文件各自实现什么方程、标定表与不确定度怎么声明与校验 |
| [03 验证与扩展](/dev/components/quad/03-verification) | 改一处要动哪些文件、先跑哪条命令、跨后端回归覆盖了什么 |

## 与 std、core 的边界

模型包只做装配、参数与布局：刚体方程、重力、地面接触算法与记录回读都来自 std，声明、编译与后端 lowering 来自 core。这架四旋翼特有的东西只有四类：四点滑橇的接触布局、电机与螺旋桨标定表、X 型力臂与反扭矩符号、19 通道传感器向量。

## 相关页面

- [quad 组件](/guide/components/quad)：安装、使用范式与排障
- [API 参考](/api/quad/index)：`fr_quad` 的完整签名与示例
- [std 实现](/dev/components/std)：复用的标准块、地面接触与记录回读
- [core 实现](/dev/components/core)：声明、编译与后端 lowering
- [开发者手册](/dev/index)：分层与验证入口
