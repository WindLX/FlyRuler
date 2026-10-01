# 快速开始

以下路径从工作区源码运行最小模型。FlyRuler 是多仓工作区，先初始化 submodule，再分别准备 core 与 std 环境。

```bash
git clone <repo-url>
cd FlyRuler
just bootstrap

cd packages/fly_ruler_core
just setup
just build-dev

cd ../fly_ruler_std
just setup
```

最小模型只需声明根输入和根输出，backend 在 `CompilerSpec` 中指定：

<<< @/snippets/core_minimal.py

运行标准 Recorder 示例：

```bash
cd packages/fly_ruler_std
just example-recorder
```

结果会写入 Parquet 与 metadata JSON。启动 Plot 时使用统一 just 命令：

```bash
cd toolkit/fly_ruler_plot
just setup
just dev-server -- --data-dir ../../packages/fly_ruler_std/results_batch
# 在另一终端：just dev-web
```

下一步：[端到端工作流](/guide/workflow)、[系统搭建](/guide/system-building)、[运行时工具](/guide/runtime)。
