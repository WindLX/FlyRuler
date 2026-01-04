//! Intermediate Representation (IR) graph definitions for FlyRuler.
//!
//! This module defines the core data structures for representing computation graphs as an IR.
//! It includes operation types, node definitions, and shape inference logic.

use serde::{Deserialize, Serialize};

use crate::model::{BlockId, PortId};

/// Axis definition for reduction or concatenation operations.
///
/// Specifies whether an operation should be performed along the row axis or column axis.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum Axis {
    /// Row axis (axis 0)
    Row = 0,
    /// Column axis (axis 1)
    Col = 1,
}

/// Index expression for advanced indexing operations.
///
/// Supports various indexing methods including single element, slicing, array indexing,
/// boolean masking, and select-all.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub enum IndexExpr {
    /// Single integer index
    Single(usize),
    /// Slice index [start:end:step]
    Slice {
        start: Option<usize>,
        end: Option<usize>,
        step: Option<isize>,
    },
    /// Integer array indexing (fancy indexing)
    Array(Vec<usize>),
    /// Boolean mask indexing
    Mask(Vec<bool>),
    /// Select all elements (equivalent to `:`)
    All,
}

/// Interpolation method for lookup operations.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum InterpMethod {
    /// Linear interpolation
    Linear,
    /// Nearest neighbor interpolation
    Nearest,
    /// Zero-order hold (step function)
    ZeroOrder,
}

/// Operation type representing all possible operations in the IR.
///
/// Operations are categorized as:
/// - Data sources (Input, State, Parameter, Constant)
/// - Data sinks (Output, Derivative, NextState)
/// - Arithmetic operations
/// - Array construction operations
/// - Linear algebra operations
/// - Element-wise functions
/// - Array operations
/// - Logical and control operations
/// - Aggregation operations
/// - Interpolation and lookup operations
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub enum OpType {
    // Data sources
    /// Signal from block input port
    Input {
        block_id: BlockId,
        port_id: PortId,
    },
    /// Current state value (x) from block state port
    State {
        block_id: BlockId,
        port_id: PortId,
    },
    /// Current discrete state value (xd) from block discrete state port
    DiscreteState {
        block_id: BlockId,
        port_id: PortId,
    },
    /// Parameter value (p) from block parameter port
    Parameter {
        block_id: BlockId,
        port_id: PortId,
    },
    /// Compile-time constant
    Constant {
        value: Vec<f64>,
    },

    // Data sinks / side effects
    /// Marks a signal as the value of a block's output port
    Output {
        block_id: BlockId,
        port_id: PortId,
    },
    /// Marks a signal as the derivative of state (x_dot)
    Derivative {
        block_id: BlockId,
        port_id: PortId,
    },
    /// Marks a signal as the next value of discrete state (xd_next)
    NextState {
        block_id: BlockId,
        port_id: PortId,
    },

    // Basic arithmetic
    Add,
    Sub,
    Mul,
    Div,
    Neg,
    Pow,

    // Array construction
    Zeros,
    ZerosLike,
    Ones,
    OnesLike,
    Eye, // Identity matrix

    // Linear algebra
    MatMul,
    Transpose,
    Dot,
    Cross,    // 3D vectors only
    Norm,     // Vector/matrix norm
    Hadamard, // Element-wise multiplication
    Outer,    // Outer product
    Inner,    // Inner product
    Trace,    // Matrix trace
    Det,      // Determinant (small matrices or symbolic)
    Inv,      // Matrix inverse
    Solve,    // Linear solve Ax = b
    Cholesky, // Cholesky decomposition
    QR,       // QR decomposition
    Eig,      // Eigenvalue decomposition (symbolic only)
    Svd,      // SVD decomposition (symbolic only)

    // Element-wise functions
    Max,
    Min,
    Clip,
    Abs,
    Sign,
    Sqrt,
    Exp,
    Exp2,  // 2^x
    Expm1, // exp(x) - 1 (numerically stable)
    Log,
    Log2,
    Log10,
    Log1p, // log(1 + x) (numerically stable)
    Sin,
    Cos,
    Tan,
    Asin,
    Acos,
    Atan,
    Atan2,
    Sinh,
    Cosh,
    Tanh,
    Asinh,
    Acosh,
    Atanh,
    Radians,
    Degrees,
    Floor,      // Round down (use with care, not differentiable)
    Ceil,       // Round up (use with care, not differentiable)
    Round,      // Round to nearest (use with care, not differentiable)
    Erf,        // Error function
    Erfc,       // Complementary error function
    Sigmoid,    // 1 / (1 + exp(-x))
    Softplus,   // log(1 + exp(x))
    Relu,       // max(0, x)
    Square,     // x^2
    Reciprocal, // 1/x
    Rsqrt,      // 1/sqrt(x)

    // Array operations
    /// Change shape to new dimensions
    Reshape {
        new_shape: Vec<usize>,
    },
    /// Flatten to 1D
    Flatten,
    /// Concatenate along existing axis
    Concat {
        axis: Axis,
    },
    /// Stack along new axis
    Stack {
        axis: usize,
    },
    /// Advanced indexing with multi-dimensional support
    GetAt {
        indices: Vec<IndexExpr>,
    },
    /// Get range slice - simplified version supporting only row or column slices
    Slice {
        axis: Axis,
        start: usize,
        end: usize,
    },
    /// Update at index - returns updated array (pure functional)
    UpdateAt {
        indices: Vec<IndexExpr>,
    },
    /// Accumulate at index - adds values at specified positions (pure functional)
    AddAt {
        indices: Vec<IndexExpr>,
    },
    /// Extract diagonal or construct diagonal matrix
    Diag {
        k: i32, // Diagonal offset, 0 for main diagonal
    },
    /// Lower triangular matrix
    Tril {
        k: i32,
    },
    /// Upper triangular matrix
    Triu {
        k: i32,
    },
    /// Squeeze dimensions (remove dimensions of size 1)
    Squeeze {
        axis: Option<usize>,
    },
    /// Expand dimensions
    Unsqueeze {
        axis: usize,
    },
    /// Split along axis
    Split {
        axis: Axis,
        indices_or_sections: Vec<usize>,
    },
    /// Repeat array
    Tile {
        reps: Vec<usize>,
    },

    // Logical and control operations
    Eq,
    Neq,
    Gt,
    Lt,
    Ge,
    Le,
    And,
    Or,
    Not,
    /// If-else conditional: IfElse(Condition, TrueValue, FalseValue)
    IfElse,

    // Aggregation operations
    Sum {
        axis: Option<Axis>,
    },
    Prod {
        axis: Option<Axis>,
    },
    Mean {
        axis: Option<Axis>,
    },
    /// Reduce max along axis
    ReduceMax {
        axis: Option<Axis>,
    },
    /// Reduce min along axis
    ReduceMin {
        axis: Option<Axis>,
    },
    /// Argmax along axis
    ArgMax {
        axis: Option<Axis>,
    },
    /// Argmin along axis
    ArgMin {
        axis: Option<Axis>,
    },

    // --- 插值 ---
    /// 1D 插值
    Interp1D {
        method: InterpMethod,
        /// 插值节点 x 坐标 (编译期已知)
        xp: Vec<f64>,
        /// 插值节点 y 值 (编译期已知)
        fp: Vec<f64>,
        /// 是否外推 (false则边界clamp)
        extrapolate: bool,
    },
    /// N维网格插值 (规则网格)
    InterpND {
        method: InterpMethod,
        /// 每个维度的网格点
        grid_points: Vec<Vec<f64>>,
        /// 网格上的值 (展平存储)
        values: Vec<f64>,
        /// 值的形状
        values_shape: Vec<usize>,
        extrapolate: bool,
    },
    /// 查找表 (1D，等距网格优化)
    LookupTable1D {
        x_min: f64,
        x_max: f64,
        values: Vec<f64>,
    },

    // --- 高级 ---
    /// 多项式求值 p(x)
    PolyVal {
        coeffs: Vec<f64>,
    },

    /// 停止梯度传播
    /// 前向传播时为 Identity，反向传播时梯度为 0
    /// 用于阻断某些路径的梯度流动
    StopGradient,

    /// 调试探针
    /// 类似于 Output，它是一个 Side Effect
    Probe {
        name: String,
        block_id: BlockId,
    },
}
