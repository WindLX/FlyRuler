# fly_ruler_std 工作指南

## 项目用途

`fly_ruler_std` 是建立在 core 上的 Python 标准库，提供标准 Block、工程函数、配平、线性化、仿真循环与 Recorder。全部 backend/native/project codegen 属于 core。

## 工具链与验证

- 查看命令：`just --list`；安装：`just setup`；格式化：`just fmt`。
- 局部测试：`just test-libs`、`just test-blocks`、`just test-runtime`，或 `just test-one <path>`。
- 项目检查与测试：`just check`、`just test`；交付前：`just pre-commit`。
- 示例：`just example-recorder`、`just example-rotation-matrix`。

## 本项目约束

- Python 类型保持严格；运行时核心数据使用明确数组/协议类型，不扩散 `Any`。
- Block 与 libs 使用 core Signal 运算和 backend API，不直接绑定 NumPy/CasADi/JAX 实现。
- CasADi 符号路径不依赖 Python 真值判断；JAX 路径避免数据相关 Python 分支与动态 shape。
- 标准物理能力优先复用已有 Block/libs，不在模型侧复制 atmosphere、wind 或 EOM 公式。
- runtime 公共 API 变化需同步 examples、下游模型和文档。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。
- 对于核心数学物理类算法或者代码，一定要做出详细注释解释，并且在 `fly_ruler_docs` 里的相关文档进行深入解释和推导。
- 不止是工作结束详细汇报，在工作途中，也需要时常汇报你发现了什么/要做什么/怎么去做/结果如何