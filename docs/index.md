---
layout: home

hero:
  name: FlyRuler
  text: 用 Python 建模，用结果理解系统
  tagline: 声明飞行器与控制系统的方程，运行仿真、比较曲线，再将同一模型交付到不同目标。
  image:
    src: /fly_ruler.svg
    alt: FlyRuler
  actions:
    - theme: brand
      text: 快速上手
      link: /guide/quickstart
    - theme: alt
      text: 深度指南
      link: /guide/
    - theme: alt
      text: 查看示例
      link: /examples/

features:
  - title: 从方程到可运行模型
    details: 用 Block 描述状态、输入、参数与方程，用 System 组合和连接。先用一个小模型看到结果，再逐步构建完整飞行器。
  - title: 一份声明，多个目标
    details: NumPy、CasADi、JAX 与 native 共用模型声明。数值设置、代码生成和产物管理各有明确入口。
  - title: 看见并解释每一步
    details: Graph 查看拓扑，Plot 比较曲线，Recorder 与 Loader 保存和回读数据。连续与离散状态的更新顺序有明确约定。
---

## 从这里开始

- **[快速上手](/guide/quickstart)**：安装发行包，复制一份 Python 脚本，比较两个增益的响应曲线。
- **[深度指南](/guide/)**：依次理解声明、方程、组合、运行、记录与多目标导出。
- **[示例](/examples/)**：按任务和难度寻找模型、数值分析和可视化的实际代码。
- **[API 参考](/api/)**：查找 core、std 与 Docs 的公开签名、参数和返回值。
- **[术语表](/guide/glossary)**：查清模型程序、目标程序、完整路径和状态时序等概念。
- **[错误与排障](/guide/components/core/07-troubleshooting)**：按声明、编译与运行阶段定位问题。

## 安装后即可开始

使用 Python 3.12+：

```bash
python -m pip install "fly-ruler>=0.2.0"
fr-docs
```

`fr-docs` 打开随包提供的本地文档；本地阅读无需 Node 或源码仓库。建模首课使用基础包中的 NumPy 后端，其他后端按任务选择，见[安装](/guide/installation)。

要阅读源码、扩展内核或贡献代码，进入独立的[开发者手册](/dev/)。
