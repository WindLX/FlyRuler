# fly_ruler_core

Signal-first 建模与编译内核；维护 Rust IR/compiler/FFI 与 Python DSL、后端 lowering。

## 事实源与入口

- **约定**：设计见 `docs/ARCHITECTURE.md`、`docs/COMPILER_BACKEND_DESIGN.md`；命令以 `just --list` 为准。
- **约定**：安装 `just setup`，扩展构建 `just build-dev`，格式/检查 `just fmt` / `just check`，交付 `just pre-commit`。
- **约定**：最窄测试用 `just test-rust-one <name>` 或 `just test-python-one <path>`；分层测试用 `just test-rust` / `just test-python`。
- `src/`、`rust/`、`python/` —— 内核实现和绑定入口

## 本目录特有边界

- **必须**：保持 `model <- ir <- compiler <- ffi` 依赖方向；FFI 不承载核心算法，Python 声明层直接写 Rust `PyIrBuilder`。
- **必须**：Python 可见编译产物使用完整 path，不泄漏 `PortId`；resource payload 留在 Python，Rust 只接收编译元数据。
- **必须**：可恢复模型输入错误返回结构化 diagnostic，不用 panic/unwrap。
- **必须**：NumPy/CasADi/JAX 语义一致；符号表达式不做 Python 真值分支。
- **必须**：修改 PyO3 API 同步 `_core.pyi`、Python wrapper、测试和文档。
- **必须**：core 维护 NumPy/CasADi/JAX、native、C++、PX4 codegen 和统一 artifact store；生成文件由模板产生。
- **默认**：大任务分阶段实施，每阶段完成后等待用户审查再继续。
