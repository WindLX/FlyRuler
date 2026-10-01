/// 编译产物 `CompiledPlan`：编译 SystemIR 得到的结果。
pub mod artifact;
/// 静态检查器：在物化之前校验 SystemIR。
pub mod check;
/// 语义编译器的结构化诊断。
pub mod diagnostics;
/// 生成系统内核的依赖切片。
pub mod execution_slice;
/// 延迟系统级 Jacobian 查询的编译。
pub mod jacobian;
/// 端口到扁平信号向量布局的映射。
pub mod layout;
/// 表达式 lowering：为复杂表达式生成合成 "Expr" 块。
pub mod lower;
/// 物化器：将 SystemIR 转换为 Topology。
pub mod materialize;
/// 编译执行计划的类型定义。
pub mod plan;
/// 信号路由：解析端口间的数据来源。
pub mod route;
/// 执行调度：拓扑排序与强连通分量分析。
pub mod schedule;

#[cfg(test)]
pub(crate) mod test_utils;
