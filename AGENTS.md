# fly_ruler_core 工作指南

## 项目用途

`fly_ruler_core` 是 Signal-first 建模与编译内核：Rust 负责 IR、拓扑、路由、布局、调度与诊断，PyO3 暴露稳定的 path-keyed API，Python 负责 DSL、后端 lowering 和生成代码。设计入口见 `docs/ARCHITECTURE.md` 与 `docs/COMPILER_BACKEND_DESIGN.md`。

## 工具链与验证

- 查看命令：`just --list`；安装：`just setup`；开发扩展：`just build-dev`。
- 格式化与检查：`just fmt`、`just check`。
- 最窄测试：`just test-rust-one <name>` 或 `just test-python-one <path>`。
- 分层测试：`just test-rust`、`just test-python`；完整测试：`just test`。
- 构建 wheel：`just build-wheel`；交付前：`just pre-commit`。

## 本项目约束

- 保持 `model <- ir <- compiler <- ffi` 的 Rust 依赖方向；FFI 不承载核心算法。
- Python 声明层直接写入 Rust `PyIrBuilder`，不维护第二份 IR。
- Rust 内部可用 ID，Python 可见编译产物必须保持 path-keyed，不泄漏 `PortId`。
- 用户模型错误返回结构化 diagnostic，不使用 panic/unwrap 处理可恢复输入错误。
- Python 后端逻辑保持 NumPy/CasADi/JAX 语义一致；符号表达式不做 Python 真值分支。
- 修改 PyO3 可见 API 时同步 `_core.pyi`、Python wrapper、测试与文档。
- resource payload 留在 Python 侧；Rust 只接收编译所需元数据。
- NumPy/CasADi/JAX、native、C++ 与 PX4 codegen 均由 core 维护并共享统一 artifact store；生成文件由模板产生，不手工修改。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。
- 对于核心数学物理类算法或者代码，一定要做出详细注释解释，并且在 `fly_ruler_docs` 里的相关文档进行深入解释和推导。
- 不止是工作结束详细汇报，在工作途中，也需要时常汇报你发现了什么/要做什么/怎么去做/结果如何
- 把大任务拆成一个个阶段，每个阶段完成后，停下来，等我审查确认后再继续