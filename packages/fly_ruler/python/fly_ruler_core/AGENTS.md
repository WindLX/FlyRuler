# fly_ruler_core

Signal-first 建模与编译内核；维护 Rust IR/compiler/FFI 与 Python DSL、后端 lowering。

## 事实源与入口

- **约定**：设计见 `../../../../docs/dev/components/core.md`；命令以统一包的 `just -f ../../justfile --list` 为准。
- **约定**：安装 `just setup`，扩展构建 `just _build-dev`，格式/检查 `just fmt` / `just check`，交付 `just pre-commit`。
- **约定**：最窄 Python 测试用 `just _test-python-one <path>`；分层测试用 `just _test-rust` / `just _test-python`，按名称筛选 Rust 用 `cargo test --manifest-path rust/Cargo.toml <name>`。
- 本目录、`../../rust/`、`../../tests/core/` —— 内核实现和绑定入口

## 本目录特有边界

- **必须**：Python 声明层直接写 Rust `PyIrBuilder`，不维护平行的建模图。
- **必须**：Python 可见编译产物使用完整 path，不泄漏 `PortId`；resource payload 留在 Python，Rust 只接收编译元数据。
- **必须**：NumPy/CasADi/JAX 语义一致；符号表达式不做 Python 真值分支。
- **必须**：core 维护 NumPy/CasADi/JAX、native、C++、PX4 codegen 和统一 artifact store；生成文件由模板产生。
