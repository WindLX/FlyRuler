//! Symbol tracing and IR graph generation during compilation.
//!
//! This module provides the `Tracer` struct which records IR operations during symbolic execution
//! of block dynamics. It maintains statistics and supports nested tracing contexts via a thread-local stack.

use std::cell::RefCell;

use crate::error::{FlyRulerError, FlyRulerResult};

use super::ids::{BlockId, SymbolId};
use super::ir::{IrGraph, IrNode, OpType};
use super::types::{DType, Dimension};

/// Statistics collected during IR tracing for debugging and performance analysis.
#[derive(Debug, Clone, Default)]
pub struct TracerStats {
    /// Number of source nodes created
    pub source_count: usize,
    /// Number of operation nodes created
    pub op_count: usize,
    /// Number of sink nodes created
    pub sink_count: usize,
    /// Number of probe nodes created
    pub probe_count: usize,
}

impl TracerStats {
    /// Returns the total number of nodes of all types.
    pub fn total_nodes(&self) -> usize {
        self.source_count + self.op_count + self.sink_count + self.probe_count
    }
}

/// A symbolic tracer that records IR operations during block execution.
///
/// This struct is responsible for recording the intermediate representation (IR) when Python
/// block logic is executed during compilation. It maintains a computation graph and provides
/// methods to add various types of nodes (sources, operations, and sinks).
pub struct Tracer {
    /// The IR graph being constructed
    pub graph: IrGraph,
    /// The block currently being traced, used for enhanced error context
    pub current_block: Option<BlockId>,
    /// Statistics about node creation
    pub stats: TracerStats,
}

impl Default for Tracer {
    fn default() -> Self {
        Self::new()
    }
}

impl Tracer {
    /// Creates a new empty tracer.
    pub fn new() -> Self {
        Self {
            graph: IrGraph::new(),
            current_block: None,
            stats: TracerStats::default(),
        }
    }

    /// Sets the block currently being traced for context in error messages.
    pub fn set_current_block(&mut self, block_id: Option<BlockId>) {
        self.current_block = block_id;
    }

    /// Returns a reference to the IR graph.
    pub fn graph(&self) -> &IrGraph {
        &self.graph
    }

    /// Returns the current statistics.
    pub fn stats(&self) -> &TracerStats {
        &self.stats
    }

    /// Returns a reference to a node by its ID.
    pub fn get_node(&self, id: SymbolId) -> Option<&IrNode> {
        self.graph.nodes.get(id)
    }

    /// Creates a source node (Input, State, Parameter, or Constant).
    ///
    /// Source nodes have known shapes and do not require shape inference.
    /// Also supports array construction operations (Zeros, Ones, Eye).
    pub fn create_source(&mut self, op: OpType, shape: Dimension) -> FlyRulerResult<SymbolId> {
        // Validate operation type
        match &op {
            OpType::Input { .. }
            | OpType::State { .. }
            | OpType::DiscreteState { .. }
            | OpType::Parameter { .. }
            | OpType::Constant { .. } => {}
            // 构造函数也是 Source 节点
            OpType::Zeros | OpType::Ones | OpType::Eye => {}
            _ => {
                return Err(self.err(&format!("Op {:?} is not a source op", op)));
            }
        }

        self.stats.source_count += 1;
        self.graph.add_node(op, vec![], Some(shape))
    }

    /// Creates a constant node with the given values.
    pub fn create_constant(&mut self, value: Vec<f64>) -> FlyRulerResult<SymbolId> {
        let shape = match value.len() {
            1 => Dimension::Scalar(),
            n => Dimension::Vector(n),
        };
        self.create_source(OpType::Constant { value }, shape)
    }

    /// Creates a scalar constant node.
    pub fn create_scalar(&mut self, value: f64) -> FlyRulerResult<SymbolId> {
        self.create_constant(vec![value])
    }

    /// Creates a zeros tensor with the specified shape.
    pub fn create_zeros(&mut self, shape: Dimension) -> FlyRulerResult<SymbolId> {
        self.create_source(OpType::Zeros, shape)
    }

    /// Creates a ones tensor with the specified shape.
    pub fn create_ones(&mut self, shape: Dimension) -> FlyRulerResult<SymbolId> {
        self.create_source(OpType::Ones, shape)
    }

    /// Creates an identity matrix of size n×n.
    pub fn create_eye(&mut self, n: usize) -> FlyRulerResult<SymbolId> {
        self.create_source(OpType::Eye, Dimension::Matrix(n, n))
    }

    /// Creates an operation node (Add, Mul, MatMul, etc.).
    ///
    /// The output shape is automatically inferred from the operation and input shapes.
    pub fn create_op(&mut self, op: OpType, parents: Vec<SymbolId>) -> FlyRulerResult<SymbolId> {
        // Verify all parent nodes exist
        for &parent_id in &parents {
            if !self.graph.nodes.contains_key(parent_id) {
                return Err(self.err(&format!(
                    "Parent node {:?} does not exist in the graph",
                    parent_id
                )));
            }
        }

        self.stats.op_count += 1;
        self.graph.add_node(op, parents, None)
    }

    /// Records a sink node (Output, Derivative, or NextState).
    ///
    /// Sink nodes represent side-effects and graph outputs.
    pub fn create_sink(&mut self, op: OpType, source_id: SymbolId) -> FlyRulerResult<SymbolId> {
        // Verify source node exists
        if !self.graph.nodes.contains_key(source_id) {
            return Err(self.err(&format!(
                "Source node {:?} does not exist in the graph",
                source_id
            )));
        }

        // Sink 节点的形状与 Source 一致 (pass-through)
        let source_shape = self.graph.nodes[source_id].shape;

        self.stats.sink_count += 1;
        self.graph.add_node(op, vec![source_id], Some(source_shape))
    }

    /// 创建一个 Probe 节点用于调试
    pub fn create_probe(&mut self, name: String, source_id: SymbolId) -> FlyRulerResult<SymbolId> {
        // 使用当前 block 或创建一个默认的 BlockId
        let block_id = self.current_block.unwrap_or_else(|| {
            // 如果没有当前 block，使用一个占位 ID
            // 这在实际使用中应该由调用者设置
            slotmap::KeyData::from_ffi(0).into()
        });

        let op = OpType::Probe { name, block_id };
        self.stats.probe_count += 1;
        self.create_sink(op, source_id)
    }

    /// 创建一元运算节点的便捷方法
    pub fn create_unary(&mut self, op: OpType, input: SymbolId) -> FlyRulerResult<SymbolId> {
        self.create_op(op, vec![input])
    }

    /// 创建二元运算节点的便捷方法
    pub fn create_binary(
        &mut self,
        op: OpType,
        lhs: SymbolId,
        rhs: SymbolId,
    ) -> FlyRulerResult<SymbolId> {
        self.create_op(op, vec![lhs, rhs])
    }

    /// Helper method for generating errors with tracing context.
    fn err(&self, msg: &str) -> FlyRulerError {
        let context = if let Some(block_id) = self.current_block {
            format!(" (in block {:?})", block_id)
        } else {
            String::new()
        };

        FlyRulerError::IrGenerationError {
            message: format!("{}{}", msg, context),
        }
    }
}

// Query and analysis methods

impl Tracer {
    /// Returns all node IDs in the graph.
    pub fn all_node_ids(&self) -> Vec<SymbolId> {
        self.graph.nodes.keys().collect()
    }

    /// Returns the shape of a node, if it exists.
    pub fn get_shape(&self, id: SymbolId) -> Option<Dimension> {
        self.graph.nodes.get(id).map(|n| n.shape)
    }

    /// Returns the data type of a node, if it exists.
    pub fn get_dtype(&self, id: SymbolId) -> Option<DType> {
        self.graph.nodes.get(id).map(|n| n.dtype)
    }

    /// Returns the operation type of a node, if it exists.
    pub fn get_op(&self, id: SymbolId) -> Option<&OpType> {
        self.graph.nodes.get(id).map(|n| &n.op)
    }

    /// Returns the parent nodes of a given node, if it exists.
    pub fn get_parents(&self, id: SymbolId) -> Option<&Vec<SymbolId>> {
        self.graph.nodes.get(id).map(|n| &n.parents)
    }

    /// Checks if a node with the given ID exists in the graph.
    pub fn contains(&self, id: SymbolId) -> bool {
        self.graph.nodes.contains_key(id)
    }

    /// Returns the total number of nodes in the graph.
    pub fn node_count(&self) -> usize {
        self.graph.nodes.len()
    }

    /// Returns all sink nodes (outputs) in the graph.
    pub fn sinks(&self) -> &[SymbolId] {
        &self.graph.sinks
    }
}

// Thread-local tracer stack management

thread_local! {
    /// Global (thread-level) tracer stack.
    ///
    /// Uses RefCell for interior mutability and Vec to support nested tracing (stack-based).
    static TRACER_STACK: RefCell<Vec<Tracer>> = const { RefCell::new(Vec::new()) };
}

/// Starts a new tracing session.
///
/// Supports nested calls (stack-based). Call `stop_tracing()` to retrieve the generated IR.
/// Usually called at the beginning of block compilation.
pub fn start_tracing() -> FlyRulerResult<()> {
    TRACER_STACK.with(|cell| {
        let mut stack = cell.borrow_mut();
        stack.push(Tracer::new());
        Ok(())
    })
}

/// 开始一个新的 Trace 会话，并设置当前 Block
pub fn start_tracing_block(block_id: BlockId) -> FlyRulerResult<()> {
    TRACER_STACK.with(|cell| {
        let mut stack = cell.borrow_mut();
        let mut tracer = Tracer::new();
        tracer.set_current_block(Some(block_id));
        stack.push(tracer);
        Ok(())
    })
}

/// 结束 Trace 会话并取回生成的 Graph
pub fn stop_tracing() -> FlyRulerResult<IrGraph> {
    TRACER_STACK.with(|cell| {
        let mut stack = cell.borrow_mut();
        match stack.pop() {
            Some(tracer) => Ok(tracer.graph),
            None => Err(FlyRulerError::IrGenerationError {
                message: "No active tracing session".to_string(),
            }),
        }
    })
}

/// 结束 Trace 会话并取回完整的 Tracer（包括统计信息）
pub fn stop_tracing_full() -> FlyRulerResult<Tracer> {
    TRACER_STACK.with(|cell| {
        let mut stack = cell.borrow_mut();
        match stack.pop() {
            Some(tracer) => Ok(tracer),
            None => Err(FlyRulerError::IrGenerationError {
                message: "No active tracing session".to_string(),
            }),
        }
    })
}

/// 检查当前是否在 Trace 上下文中
pub fn is_tracing() -> bool {
    TRACER_STACK.with(|cell| !cell.borrow().is_empty())
}

/// 获取当前 Trace 深度（嵌套层数）
pub fn tracing_depth() -> usize {
    TRACER_STACK.with(|cell| cell.borrow().len())
}

/// 这是一个给 PySymbol 调用的帮助函数
/// 它尝试获取当前线程的 Tracer 并执行闭包
pub fn with_tracer<F, R>(f: F) -> FlyRulerResult<R>
where
    F: FnOnce(&mut Tracer) -> FlyRulerResult<R>,
{
    TRACER_STACK.with(|cell| {
        let mut stack = cell.borrow_mut();
        match stack.last_mut() {
            Some(tracer) => f(tracer),
            None => Err(FlyRulerError::IrGenerationError {
                message: "Operation performed outside of tracing context. Are you running this inside a block dynamics function during compilation?".to_string(),
            }),
        }
    })
}

/// 只读访问当前 Tracer
pub fn with_tracer_ref<F, R>(f: F) -> FlyRulerResult<R>
where
    F: FnOnce(&Tracer) -> R,
{
    TRACER_STACK.with(|cell| {
        let stack = cell.borrow();
        match stack.last() {
            Some(tracer) => Ok(f(tracer)),
            None => Err(FlyRulerError::IrGenerationError {
                message: "Operation performed outside of tracing context.".to_string(),
            }),
        }
    })
}

// ==========================================
// 单元测试
// ==========================================

#[cfg(test)]
mod tests {
    use super::*;
    use crate::core::ids::PortId;
    use crate::core::types::Dimension;

    // 辅助函数：创建测试用的 BlockId 和 PortId
    fn make_block_id(n: u64) -> BlockId {
        slotmap::KeyData::from_ffi(n).into()
    }

    fn make_port_id(n: u64) -> PortId {
        slotmap::KeyData::from_ffi(n).into()
    }

    // ==========================================
    // Tracer 基础功能测试
    // ==========================================

    #[test]
    fn test_tracer_new() {
        let tracer = Tracer::new();
        assert_eq!(tracer.node_count(), 0);
        assert!(tracer.current_block.is_none());
        assert_eq!(tracer.stats().total_nodes(), 0);
    }

    #[test]
    fn test_tracer_create_source_input() {
        let mut tracer = Tracer::new();
        let block_id = make_block_id(1);
        let port_id = make_port_id(1);

        let op = OpType::Input { block_id, port_id };
        let id = tracer.create_source(op, Dimension::Vector(3)).unwrap();

        assert_eq!(tracer.node_count(), 1);
        assert_eq!(tracer.stats().source_count, 1);
        assert_eq!(tracer.get_shape(id), Some(Dimension::Vector(3)));
    }

    #[test]
    fn test_tracer_create_constant() {
        let mut tracer = Tracer::new();

        // 标量常量
        let scalar_id = tracer.create_scalar(3.14).unwrap();
        assert_eq!(tracer.get_shape(scalar_id), Some(Dimension::Scalar()));

        // 向量常量
        let vec_id = tracer.create_constant(vec![1.0, 2.0, 3.0]).unwrap();
        assert_eq!(tracer.get_shape(vec_id), Some(Dimension::Vector(3)));
    }

    #[test]
    fn test_tracer_create_zeros_ones_eye() {
        let mut tracer = Tracer::new();

        // zeros
        let zeros_id = tracer.create_zeros(Dimension::Vector(5)).unwrap();
        assert_eq!(tracer.get_shape(zeros_id), Some(Dimension::Vector(5)));

        // ones
        let ones_id = tracer.create_ones(Dimension::Matrix(3, 4)).unwrap();
        assert_eq!(tracer.get_shape(ones_id), Some(Dimension::Matrix(3, 4)));

        // eye
        let eye_id = tracer.create_eye(3).unwrap();
        assert_eq!(tracer.get_shape(eye_id), Some(Dimension::Matrix(3, 3)));

        assert_eq!(tracer.stats().source_count, 3);
    }

    #[test]
    fn test_tracer_create_op_add() {
        let mut tracer = Tracer::new();

        let a = tracer.create_constant(vec![1.0, 2.0, 3.0]).unwrap();
        let b = tracer.create_constant(vec![4.0, 5.0, 6.0]).unwrap();
        let c = tracer.create_op(OpType::Add, vec![a, b]).unwrap();

        assert_eq!(tracer.get_shape(c), Some(Dimension::Vector(3)));
        assert_eq!(tracer.stats().source_count, 2);
        assert_eq!(tracer.stats().op_count, 1);
    }

    #[test]
    fn test_tracer_create_op_matmul() {
        let mut tracer = Tracer::new();

        let a = tracer.create_ones(Dimension::Matrix(2, 3)).unwrap();
        let b = tracer.create_ones(Dimension::Matrix(3, 4)).unwrap();
        let c = tracer.create_op(OpType::MatMul, vec![a, b]).unwrap();

        assert_eq!(tracer.get_shape(c), Some(Dimension::Matrix(2, 4)));
    }

    #[test]
    fn test_tracer_create_sink() {
        let mut tracer = Tracer::new();
        let block_id = make_block_id(1);
        let port_id = make_port_id(1);

        let a = tracer.create_constant(vec![1.0, 2.0, 3.0]).unwrap();
        let output = tracer
            .create_sink(OpType::Output { block_id, port_id }, a)
            .unwrap();

        assert_eq!(tracer.get_shape(output), Some(Dimension::Vector(3)));
        assert_eq!(tracer.stats().sink_count, 1);
        assert_eq!(tracer.sinks().len(), 1);
    }

    #[test]
    fn test_tracer_create_probe() {
        let mut tracer = Tracer::new();
        let block_id = make_block_id(1);
        tracer.set_current_block(Some(block_id));

        let a = tracer.create_scalar(42.0).unwrap();
        let probe_id = tracer.create_probe("debug_value".to_string(), a).unwrap();

        assert_eq!(tracer.get_shape(probe_id), Some(Dimension::Scalar()));
        assert_eq!(tracer.stats().probe_count, 1);
    }

    #[test]
    fn test_tracer_invalid_parent() {
        let mut tracer = Tracer::new();

        // 使用不存在的父节点
        let fake_id: SymbolId = slotmap::KeyData::from_ffi(999).into();
        let result = tracer.create_op(OpType::Neg, vec![fake_id]);

        assert!(result.is_err());
    }

    #[test]
    fn test_tracer_invalid_source_op() {
        let mut tracer = Tracer::new();

        // Add 不是 Source 操作
        let result = tracer.create_source(OpType::Add, Dimension::Scalar());
        assert!(result.is_err());
    }

    #[test]
    fn test_tracer_chain_operations() {
        let mut tracer = Tracer::new();

        // 创建一个简单的计算链: sin(a + b) * c
        let a = tracer.create_constant(vec![1.0]).unwrap();
        let b = tracer.create_constant(vec![2.0]).unwrap();
        let c = tracer.create_constant(vec![3.0]).unwrap();

        let sum = tracer.create_binary(OpType::Add, a, b).unwrap();
        let sin_sum = tracer.create_unary(OpType::Sin, sum).unwrap();
        let result = tracer.create_binary(OpType::Mul, sin_sum, c).unwrap();

        assert_eq!(tracer.get_shape(result), Some(Dimension::Scalar()));
        assert_eq!(tracer.node_count(), 6);
        assert_eq!(tracer.stats().source_count, 3);
        assert_eq!(tracer.stats().op_count, 3);
    }

    // ==========================================
    // Thread Local Context 测试
    // ==========================================

    #[test]
    fn test_tracing_context_basic() {
        // 确保开始时没有 tracing
        assert!(!is_tracing());

        // 开始 tracing
        start_tracing().unwrap();
        assert!(is_tracing());
        assert_eq!(tracing_depth(), 1);

        // 在上下文中创建节点
        let id = with_tracer(|t| t.create_scalar(1.0)).unwrap();

        // 验证节点存在
        let shape = with_tracer_ref(|t| t.get_shape(id)).unwrap();
        assert_eq!(shape, Some(Dimension::Scalar()));

        // 结束 tracing
        let graph = stop_tracing().unwrap();
        assert!(!is_tracing());
        assert_eq!(graph.nodes.len(), 1);
    }

    #[test]
    fn test_tracing_context_nested() {
        start_tracing().unwrap();
        assert_eq!(tracing_depth(), 1);

        // 外层创建节点
        let outer_id = with_tracer(|t| t.create_scalar(1.0)).unwrap();

        // 嵌套 tracing
        start_tracing().unwrap();
        assert_eq!(tracing_depth(), 2);

        // 内层创建节点
        with_tracer(|t| t.create_scalar(2.0)).unwrap();

        // 结束内层
        let inner_graph = stop_tracing().unwrap();
        assert_eq!(tracing_depth(), 1);
        assert_eq!(inner_graph.nodes.len(), 1);

        // 外层节点应该仍然存在于外层 tracer
        let outer_shape = with_tracer_ref(|t| t.get_shape(outer_id)).unwrap();
        assert_eq!(outer_shape, Some(Dimension::Scalar()));

        // 外层 tracer 应该只有一个节点（内层创建的节点不会添加到外层）
        let outer_node_count = with_tracer_ref(|t| t.node_count()).unwrap();
        assert_eq!(outer_node_count, 1);

        // 结束外层
        let outer_graph = stop_tracing().unwrap();
        assert!(!is_tracing());
        assert_eq!(outer_graph.nodes.len(), 1);
    }

    #[test]
    fn test_tracing_context_with_block() {
        let block_id = make_block_id(42);

        start_tracing_block(block_id).unwrap();

        // 验证 current_block 被设置
        let current = with_tracer_ref(|t| t.current_block).unwrap();
        assert_eq!(current, Some(block_id));

        stop_tracing().unwrap();
    }

    #[test]
    fn test_tracing_outside_context_error() {
        assert!(!is_tracing());

        // 在没有上下文时尝试操作应该失败
        let result = with_tracer(|t| t.create_scalar(1.0));
        assert!(result.is_err());
    }

    #[test]
    fn test_stop_tracing_without_start_error() {
        assert!(!is_tracing());

        let result = stop_tracing();
        assert!(result.is_err());
    }

    #[test]
    fn test_stop_tracing_full() {
        start_tracing().unwrap();

        with_tracer(|t| {
            t.create_scalar(1.0)?;
            t.create_scalar(2.0)?;
            Ok(())
        })
        .unwrap();

        let tracer = stop_tracing_full().unwrap();
        assert_eq!(tracer.stats().source_count, 2);
        assert_eq!(tracer.node_count(), 2);
    }
}
