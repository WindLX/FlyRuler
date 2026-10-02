# fly-ruler

飞行器建模、编译、仿真与分析的 Python 包，包含 `fly_ruler_core`、`fly_ruler_std` 和原生 Rust 扩展。保留类型声明、`py.typed` 与代码生成模板。

Graph 与 Plot 是同版本的独立二进制工具，通过 GitHub Release 的安装脚本安装；Python wheel 不包含它们。使用与维护说明见主仓文档：[core](../../docs/guide/components/core.md)、[std](../../docs/guide/components/std.md)、[Graph](../../docs/guide/components/graph.md)与[Plot](../../docs/guide/components/plot.md)。

源码开发运行 `just setup-dev`，随后 `just check`、`just test`；`just build` 直接用 Maturin 构建本机 wheel。Linux 发行由版本 tag 流水线在 manylinux 2.28 中构建；Graph/Plot 在各自目录执行 `just build`。
