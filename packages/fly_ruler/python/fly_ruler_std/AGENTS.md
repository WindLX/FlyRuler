# fly_ruler_std

建立在 core 上的 Python 标准库，提供 Blocks、工程函数、配平、线性化、仿真循环和 Recorder。

## 事实源与入口

- **约定**：命令以统一包的 `just -f ../../justfile --list` 为准；安装/格式化用 `just setup` / `just fmt`，项目门 `just check` / `just test` / `just pre-commit`。
- **约定**：窄测试用 `just test-libs`、`just test-blocks`、`just test-runtime` 或 `just test-python-one <path>`；示例用 `just example-recorder` / `just example-rotation-matrix`。
- 本目录、`../../tests/std/` —— 公共 Block、运行时与工程函数

## 本目录特有边界

- **必须**：运行时核心数据使用明确数组/协议类型并保持严格类型。
- **必须**：Block 与 libs 使用 core Signal 运算和 backend API，不直接绑定 NumPy/CasADi/JAX 实现。
- **必须**：CasADi 符号路径不依赖 Python 真值判断；JAX 路径避免数据相关分支与动态 shape。
- **必须**：标准物理能力复用已有 Block/libs，不复制 atmosphere、wind 或 EOM 公式。
- **必须**：runtime 公共 API 变化同步 examples、下游模型和文档。
