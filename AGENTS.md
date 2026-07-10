# fly_ruler_std 工作指南

## 项目用途

`fly_ruler_std` 是建立在 core 上的 Python 标准库，提供标准 Block、工程函数、配平、线性化、仿真循环、Recorder 与多目标 native codegen。它不复制 core 的编译器职责。

## 工具链与验证

- 查看命令：`just --list`；安装：`just setup`；格式化：`just fmt`。
- 局部测试：`just test-libs`、`just test-blocks`、`just test-runtime`、`just test-codegen`，或 `just test-one <path>`。
- 项目检查与测试：`just check`、`just test`；交付前：`just pre-commit`。
- 示例：`just example-recorder`、`just example-codegen`。

## 本项目约束

- Python 类型保持严格；运行时核心数据使用明确数组/协议类型，不扩散 `Any`。
- Block 与 libs 使用 core Signal 运算和 backend API，不直接绑定 NumPy/CasADi/JAX 实现。
- CasADi 符号路径不依赖 Python 真值判断；JAX 路径避免数据相关 Python 分支与动态 shape。
- 标准物理能力优先复用已有 Block/libs，不在模型侧复制 atmosphere、wind 或 EOM 公式。
- native/cpp/PX4 codegen 共享同一模型契约；生成文件由模板产生，不手工修改。
- runtime 公共 API 变化需同步 examples、下游模型和文档。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。
