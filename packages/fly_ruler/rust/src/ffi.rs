//! Python FFI 边界层。
//!
//! 各子模块用 PyO3 把 Rust 侧的 IR、编译器与运行时元数据包装成 Python 可见的
//! `Py*` 类型，只做参数与返回值的边界转换；编译与数值算法留在 `crate::model`、
//! `crate::ir`、`crate::compiler`。

/// 建模期声明句柄（`PySignal`、`PyResource`、`PyBlockHandle` 等）的 FFI 包装。
pub mod authoring;
/// 块接口元数据（`PyPortSpec`、`PyBlockInterface`）的 FFI 包装。
pub mod block_interface;
/// Declaration budget boundary.
pub mod budget;
/// `PyIrBuilder` 与 `_fr_*` 声明函数，把 Python 建模调用累加为 `SystemIr`。
pub mod builder;
/// 编译器入口与编译产物（`PyCompiler`、`PyCompiledPlan`）的 FFI 包装。
pub mod compiled;
/// 编译诊断（`PyDiagnostic`）的 FFI 包装。
pub mod diagnostic;
/// 供 Python 主动抛出的 FlyRuler 错误构造函数。
pub mod errors;
/// 运行时执行元数据的只读 FFI 视图。
pub mod runtime;
/// Rust 类型到 Python 对象的转换工具。
pub mod utils;
