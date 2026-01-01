//! Intermediate Representation (IR) graph definitions for FlyRuler.
//!
//! This module defines the core data structures for representing computation graphs as an IR.
//! It includes operation types, node definitions, and shape inference logic.

use serde::{Deserialize, Serialize};
use slotmap::SlotMap;

use crate::error::{FlyRulerError, FlyRulerResult};

use super::ids::{BlockId, PortId, SymbolId};
use super::types::{DType, Dimension};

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

/// A node in the IR graph representing a single operation.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct IrNode {
    /// Unique identifier for this node
    pub id: SymbolId,
    /// The operation performed by this node
    pub op: OpType,
    /// IDs of input signal nodes that this node depends on
    pub parents: Vec<SymbolId>,
    /// Strictly inferred shape of the output
    pub shape: Dimension,
    /// Data type of the output
    pub dtype: DType,
}

/// An intermediate representation (IR) graph containing all operations and their dependencies.
///
/// The graph uses slot mapping for efficient node storage and tracks sink nodes
/// that represent outputs, derivatives, and next state updates.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct IrGraph {
    /// All nodes in the graph, indexed by SignalId
    pub nodes: SlotMap<SymbolId, IrNode>,
    /// IDs of all sink nodes (Output, Derivative, NextState) representing graph outputs
    pub sinks: Vec<SymbolId>,
}

impl IrGraph {
    pub fn new() -> Self {
        Self {
            nodes: SlotMap::with_key(),
            sinks: Vec::new(),
        }
    }

    /// 向图中添加一个节点，并自动执行形状推断
    pub fn add_node(
        &mut self,
        op: OpType,
        parents: Vec<SymbolId>,
        // 对于 Source 节点，形状由外部指定；对于计算节点，形状由推断得出
        explicit_shape: Option<Dimension>,
    ) -> FlyRulerResult<SymbolId> {
        // 1. 获取父节点的形状和类型
        let parent_meta: Vec<(Dimension, DType)> = parents
            .iter()
            .map(|pid| {
                let node = &self.nodes[*pid];
                (node.shape, node.dtype)
            })
            .collect();

        // 2. 形状推断 (Shape Inference)
        let (shape, dtype) = if let Some(s) = explicit_shape {
            // Source 节点 (Input, State...) 直接使用传入的形状
            (s, DType::Float) // 默认 F64，除非另有指定
        } else {
            // 计算节点，执行推断
            self.infer_shape_and_type(&op, &parent_meta)?
        };

        // 3. 创建节点
        let node_id = self.nodes.insert_with_key(|key| IrNode {
            id: key,
            op: op.clone(),
            parents,
            shape,
            dtype,
        });

        // 4. 如果是 Sink 节点，记录下来
        if matches!(
            op,
            OpType::Output { .. } | OpType::Derivative { .. } | OpType::NextState { .. }
        ) {
            self.sinks.push(node_id);
        }

        Ok(node_id)
    }

    /// 核心逻辑：根据操作码和输入推断输出的形状和类型
    fn infer_shape_and_type(
        &self,
        op: &OpType,
        parents: &[(Dimension, DType)],
    ) -> FlyRulerResult<(Dimension, DType)> {
        use Dimension::*;
        use OpType::*;

        if parents.is_empty() {
            return Ok((Scalar(), DType::Float));
        }

        let (shape0, dtype0) = parents[0];

        match op {
            // --- 数据源 (Source nodes 不应通过此路径) ---
            Input { .. }
            | State { .. }
            | DiscreteState { .. }
            | Parameter { .. }
            | Constant { .. } => Err(self.err("Source nodes should use explicit_shape")),

            // --- 数据汇 (Sink nodes) ---
            Output { .. } | Derivative { .. } | NextState { .. } => {
                if parents.len() != 1 {
                    return Err(self.err("Sink requires 1 parent"));
                }
                Ok((shape0, dtype0))
            }

            // --- 一元运算 (保持形状和类型) ---
            Neg | Abs | Sign | Sqrt | Exp | Exp2 | Expm1 | Log | Log2 | Log10 | Log1p | Sin
            | Cos | Tan | Asin | Acos | Atan | Sinh | Cosh | Tanh | Asinh | Acosh | Atanh
            | Radians | Degrees | Floor | Ceil | Round | Erf | Erfc | Sigmoid | Softplus | Relu
            | Square | Reciprocal | Rsqrt => Ok((shape0, dtype0)),

            // --- 逐元素二元运算 (广播规则) ---
            Add | Sub | Mul | Div | Pow | Hadamard => {
                if parents.len() != 2 {
                    return Err(self.err("Binary op requires 2 args"));
                }
                let (shape1, dtype1) = parents[1];
                if dtype0 != dtype1 {
                    return Err(self.err("DType mismatch in binary operation"));
                }
                let result_shape = self.broadcast_shapes(shape0, shape1)?;
                Ok((result_shape, dtype0))
            }

            // --- 矩阵乘法 ---
            MatMul => {
                if parents.len() != 2 {
                    return Err(self.err("MatMul requires 2 args"));
                }
                let (shape1, _) = parents[1];
                match (shape0, shape1) {
                    (Matrix(m, k1), Matrix(k2, n)) => {
                        if k1 != k2 {
                            return Err(self.err(&format!(
                                "MatMul inner dimension mismatch: {} != {}",
                                k1, k2
                            )));
                        }
                        Ok((Matrix(m, n), DType::Float))
                    }
                    (Matrix(m, k), Vector(n)) => {
                        if k != n {
                            return Err(self.err("MatMul Matrix(m,k) @ Vector(n) requires k==n"));
                        }
                        Ok((Vector(m), DType::Float))
                    }
                    (Vector(m), Matrix(k, n)) => {
                        if m != k {
                            return Err(self.err("MatMul Vector(m) @ Matrix(k,n) requires m==k"));
                        }
                        Ok((Vector(n), DType::Float))
                    }
                    (Scalar(), s) | (s, Scalar()) => Ok((s, DType::Float)),
                    _ => Err(self.err("Invalid shapes for MatMul")),
                }
            }

            // --- 转置 ---
            Transpose => match shape0 {
                Scalar() => Ok((Scalar(), dtype0)),
                Vector(n) => Ok((Vector(n), dtype0)),
                Matrix(r, c) => Ok((Matrix(c, r), dtype0)),
            },

            // --- 点积 ---
            Dot | Inner => {
                if parents.len() != 2 {
                    return Err(self.err("Dot/Inner requires 2 args"));
                }
                let (shape1, _) = parents[1];
                if shape0.num_elements() != shape1.num_elements() {
                    return Err(self.err("Dot product requires equal-length vectors"));
                }
                Ok((Scalar(), DType::Float))
            }

            // --- 外积 ---
            Outer => {
                if parents.len() != 2 {
                    return Err(self.err("Outer requires 2 args"));
                }
                let (shape1, _) = parents[1];
                let n = shape0.num_elements();
                let m = shape1.num_elements();
                Ok((Matrix(n, m), DType::Float))
            }

            // --- 叉积 (仅限 3D 向量) ---
            Cross => {
                if parents.len() != 2 {
                    return Err(self.err("Cross requires 2 args"));
                }
                let (shape1, _) = parents[1];
                if shape0 != Vector(3) || shape1 != Vector(3) {
                    return Err(self.err("Cross product only works with 3D vectors"));
                }
                Ok((Vector(3), DType::Float))
            }

            // --- 范数 ---
            Norm => Ok((Scalar(), DType::Float)),

            // --- 矩阵迹 ---
            Trace => match shape0 {
                Matrix(r, c) if r == c => Ok((Scalar(), DType::Float)),
                _ => Err(self.err("Trace requires square matrix")),
            },

            // --- 行列式 ---
            Det => match shape0 {
                Matrix(r, c) if r == c => Ok((Scalar(), DType::Float)),
                _ => Err(self.err("Determinant requires square matrix")),
            },

            // --- 矩阵逆 ---
            Inv => match shape0 {
                Matrix(r, c) if r == c => Ok((Matrix(r, c), DType::Float)),
                _ => Err(self.err("Inverse requires square matrix")),
            },

            // --- 线性求解 Ax = b ---
            Solve => {
                if parents.len() != 2 {
                    return Err(self.err("Solve requires 2 args (A, b)"));
                }
                let (shape1, _) = parents[1];
                match (shape0, shape1) {
                    (Matrix(n, m), Vector(k)) if n == m && n == k => Ok((Vector(n), DType::Float)),
                    (Matrix(n, m), Matrix(k, p)) if n == m && n == k => {
                        Ok((Matrix(n, p), DType::Float))
                    }
                    _ => Err(self.err("Solve: incompatible shapes")),
                }
            }

            // --- Cholesky 分解 ---
            Cholesky => match shape0 {
                Matrix(r, c) if r == c => Ok((Matrix(r, c), DType::Float)),
                _ => Err(self.err("Cholesky requires square matrix")),
            },

            // --- QR 分解 (返回 Q) ---
            QR => match shape0 {
                Matrix(m, n) => Ok((Matrix(m, n.min(m)), DType::Float)),
                _ => Err(self.err("QR requires matrix")),
            },

            // --- 特征值/SVD (简化: 返回主要结果) ---
            Eig | Svd => {
                match shape0 {
                    Matrix(r, c) if r == c => Ok((Vector(r), DType::Float)), // 返回特征值/奇异值
                    _ => Err(self.err("Eig/Svd requires square matrix")),
                }
            }

            // --- 构造 ---
            Zeros | Ones | OnesLike | ZerosLike => Ok((shape0, DType::Float)),
            Eye => Ok((shape0, DType::Float)),

            // --- Flatten ---
            Flatten => {
                let n = shape0.num_elements();
                Ok((Vector(n), dtype0))
            }

            // --- Reshape ---
            Reshape { new_shape } => {
                let old_elements = shape0.num_elements();
                let new_elements: usize = new_shape.iter().product();
                if old_elements != new_elements {
                    return Err(self.err(&format!(
                        "Reshape size mismatch: {} != {}",
                        old_elements, new_elements
                    )));
                }
                let new_dim = match new_shape.as_slice() {
                    [] => Scalar(),
                    [n] => Vector(*n),
                    [r, c] => Matrix(*r, *c),
                    _ => return Err(self.err("Only 0D, 1D, 2D reshapes supported")),
                };
                Ok((new_dim, dtype0))
            }

            // --- Concat ---
            Concat { axis } => {
                if parents.is_empty() {
                    return Err(self.err("Concat requires at least 1 arg"));
                }
                let mut total_dim = 0;
                let mut other_dim = 0;
                let mut first = true;

                for (s, _) in parents {
                    match (*axis, s) {
                        (Axis::Row, Matrix(r, c)) => {
                            if first {
                                other_dim = *c;
                                first = false;
                            } else if *c != other_dim {
                                return Err(self.err("Concat dimension mismatch on column"));
                            }
                            total_dim += r;
                        }
                        (Axis::Row, Vector(n)) => {
                            if first {
                                other_dim = 1;
                                first = false;
                            } else if other_dim != 1 {
                                return Err(
                                    self.err("Cannot concat Vector with Matrix on row axis")
                                );
                            }
                            total_dim += n;
                        }
                        (Axis::Col, Matrix(r, c)) => {
                            if first {
                                other_dim = *r;
                                first = false;
                            } else if *r != other_dim {
                                return Err(self.err("Concat dimension mismatch on row"));
                            }
                            total_dim += c;
                        }
                        (Axis::Col, Vector(n)) => {
                            if first {
                                other_dim = *n;
                                first = false;
                            } else if other_dim != *n {
                                return Err(self.err(
                                    "Cannot concat vectors with different lengths on col axis",
                                ));
                            }
                            total_dim += 1;
                        }
                        _ => return Err(self.err("Concat unsupported shape combination")),
                    }
                }
                let result_shape = match axis {
                    Axis::Row => Matrix(total_dim, other_dim),
                    Axis::Col => Matrix(other_dim, total_dim),
                };
                Ok((result_shape, DType::Float))
            }

            // --- Stack (创建新轴) ---
            Stack { axis: _ } => {
                // 所有输入必须同形状，输出增加一个维度
                let n = parents.len();
                for (s, _) in parents.iter().skip(1) {
                    if *s != shape0 {
                        return Err(self.err("Stack requires all inputs to have the same shape"));
                    }
                }
                match shape0 {
                    Scalar() => Ok((Vector(n), DType::Float)),
                    Vector(m) => Ok((Matrix(n, m), DType::Float)), // 简化处理
                    Matrix(_, _) => Err(self.err("Stack for 3D+ not supported")),
                }
            }

            // --- 高级索引 GetAt ---
            GetAt { indices } => {
                // 简化：假设返回根据索引确定的形状
                // 实际形状推断需要分析 indices
                self.infer_indexing_shape(shape0, indices, dtype0)
            }

            // --- Slice ---
            Slice { axis, start, end } => match (*axis, shape0) {
                (Axis::Row, Matrix(r, c)) => {
                    if *end > r || *start >= *end {
                        return Err(self.err("Invalid slice range for rows"));
                    }
                    Ok((Matrix(*end - *start, c), dtype0))
                }
                (Axis::Col, Matrix(r, c)) => {
                    if *end > c || *start >= *end {
                        return Err(self.err("Invalid slice range for columns"));
                    }
                    Ok((Matrix(r, *end - *start), dtype0))
                }
                (Axis::Row, Vector(n)) => {
                    if *end > n || *start >= *end {
                        return Err(self.err("Invalid slice range for vector"));
                    }
                    Ok((Vector(*end - *start), dtype0))
                }
                _ => Err(self.err("Slice unsupported for this shape")),
            },

            // --- UpdateAt / AddAt (纯函数式，返回新数组) ---
            UpdateAt { indices: _ } | AddAt { indices: _ } => {
                // 返回与输入相同的形状
                if parents.len() < 2 {
                    return Err(self.err("UpdateAt/AddAt requires array and value"));
                }
                Ok((shape0, dtype0))
            }

            // --- Diag ---
            Diag { k } => {
                match shape0 {
                    Vector(n) => {
                        // 从向量构造对角矩阵
                        let size = n + k.unsigned_abs() as usize;
                        Ok((Matrix(size, size), dtype0))
                    }
                    Matrix(r, c) => {
                        // 从矩阵提取对角线
                        let offset = k.unsigned_abs() as usize;
                        let diag_len = if *k >= 0 {
                            r.min(c.saturating_sub(offset))
                        } else {
                            c.min(r.saturating_sub(offset))
                        };
                        Ok((Vector(diag_len), dtype0))
                    }
                    Scalar() => Err(self.err("Cannot extract diagonal from scalar")),
                }
            }

            // --- Tril / Triu ---
            Tril { k: _ } | Triu { k: _ } => match shape0 {
                Matrix(r, c) => Ok((Matrix(r, c), dtype0)),
                _ => Err(self.err("Tril/Triu requires matrix")),
            },

            // --- Squeeze ---
            Squeeze { axis: _ } => {
                // 简化：假设移除所有大小为1的维度
                match shape0 {
                    Matrix(1, 1) => Ok((Scalar(), dtype0)),
                    Matrix(1, c) => Ok((Vector(c), dtype0)),
                    Matrix(r, 1) => Ok((Vector(r), dtype0)),
                    Vector(1) => Ok((Scalar(), dtype0)),
                    _ => Ok((shape0, dtype0)),
                }
            }

            // --- Unsqueeze ---
            Unsqueeze { axis } => match shape0 {
                Scalar() => Ok((Vector(1), dtype0)),
                Vector(n) => {
                    if *axis == 0 {
                        Ok((Matrix(1, n), dtype0))
                    } else {
                        Ok((Matrix(n, 1), dtype0))
                    }
                }
                Matrix(_, _) => Err(self.err("Unsqueeze for 3D+ not supported")),
            },

            // --- Split ---
            Split {
                axis: _,
                indices_or_sections: _,
            } => {
                // Split 返回多个数组，这里简化返回第一个的形状
                // 实际上应该返回元组，需要特殊处理
                Ok((shape0, dtype0))
            }

            // --- Tile ---
            Tile { reps } => match shape0 {
                Vector(n) => {
                    let rep = reps.first().copied().unwrap_or(1);
                    Ok((Vector(n * rep), dtype0))
                }
                Matrix(r, c) => {
                    let rep_r = reps.first().copied().unwrap_or(1);
                    let rep_c = reps.get(1).copied().unwrap_or(1);
                    Ok((Matrix(r * rep_r, c * rep_c), dtype0))
                }
                Scalar() => Ok((Scalar(), dtype0)),
            },

            // --- 逻辑比较 ---
            Eq | Neq | Gt | Lt | Ge | Le => {
                if parents.len() != 2 {
                    return Err(self.err("Comparison requires 2 args"));
                }
                let (shape1, _) = parents[1];
                let result_shape = self.broadcast_shapes(shape0, shape1)?;
                Ok((result_shape, DType::Bool))
            }

            // --- 逻辑运算 ---
            And | Or => {
                if parents.len() != 2 {
                    return Err(self.err("Logic op requires 2 args"));
                }
                let (shape1, _) = parents[1];
                if shape0 != shape1 && shape0 != Scalar() && shape1 != Scalar() {
                    return Err(self.err("Logic op shape mismatch"));
                }
                let result_shape = if shape0 == Scalar() { shape1 } else { shape0 };
                Ok((result_shape, DType::Bool))
            }

            Not => Ok((shape0, DType::Bool)),

            // --- IfElse ---
            IfElse => {
                if parents.len() != 3 {
                    return Err(self.err("IfElse requires 3 args (cond, true_val, false_val)"));
                }
                let (cond_shape, cond_type) = parents[0];
                let (true_shape, true_type) = parents[1];
                let (false_shape, false_type) = parents[2];

                if cond_type != DType::Bool {
                    return Err(self.err("IfElse condition must be Bool"));
                }
                if true_type != false_type {
                    return Err(self.err("IfElse branches must have same type"));
                }
                if true_shape != false_shape {
                    return Err(self.err("IfElse branches must have same shape"));
                }
                if cond_shape != Scalar() && cond_shape != true_shape {
                    return Err(self.err("IfElse condition shape incompatible with branches"));
                }
                Ok((true_shape, true_type))
            }

            // --- 聚合操作 ---
            Sum { axis }
            | Prod { axis }
            | Mean { axis }
            | ReduceMax { axis }
            | ReduceMin { axis } => match axis {
                None => Ok((Scalar(), DType::Float)),
                Some(Axis::Row) => match shape0 {
                    Matrix(_, c) => Ok((Vector(c), DType::Float)),
                    Vector(_) | Scalar() => Ok((Scalar(), DType::Float)),
                },
                Some(Axis::Col) => match shape0 {
                    Matrix(r, _) => Ok((Vector(r), DType::Float)),
                    Vector(_) | Scalar() => Ok((Scalar(), DType::Float)),
                },
            },

            // --- ArgMax / ArgMin ---
            ArgMax { axis } | ArgMin { axis } => {
                match axis {
                    None => Ok((Scalar(), DType::Float)), // 返回展平后的索引
                    Some(Axis::Row) => match shape0 {
                        Matrix(_, c) => Ok((Vector(c), DType::Float)),
                        _ => Ok((Scalar(), DType::Float)),
                    },
                    Some(Axis::Col) => match shape0 {
                        Matrix(r, _) => Ok((Vector(r), DType::Float)),
                        _ => Ok((Scalar(), DType::Float)),
                    },
                }
            }

            // --- 插值 ---
            Interp1D { .. } => {
                // 输入是查询点，输出与查询点同形状
                Ok((shape0, DType::Float))
            }

            InterpND { .. } => {
                // 输入是查询点坐标，输出是标量或与批次维度相关
                // 简化：假设输入是单个查询点，输出标量
                // 如果输入是多个点，需要更复杂的推断
                match shape0 {
                    Vector(_) => Ok((Scalar(), DType::Float)),     // 单点查询
                    Matrix(n, _) => Ok((Vector(n), DType::Float)), // n个点查询
                    Scalar() => Ok((Scalar(), DType::Float)),
                }
            }

            LookupTable1D { .. } => Ok((shape0, DType::Float)),

            // --- PolyVal ---
            PolyVal { .. } => Ok((shape0, DType::Float)),

            // --- StopGradient ---
            // 形状和类型与输入完全相同
            StopGradient => Ok((shape0, dtype0)),

            // --- Probe ---
            Probe { .. } => Ok((shape0, dtype0)),

            // --- Atan2 ---
            Atan2 => {
                if parents.len() != 2 {
                    return Err(self.err("Atan2 requires 2 args"));
                }
                let (shape1, _) = parents[1];
                let result_shape = self.broadcast_shapes(shape0, shape1)?;
                Ok((result_shape, DType::Float))
            }

            // --- Max, Min (逐元素) ---
            Max | Min => {
                if parents.len() != 2 {
                    return Err(self.err("Max/Min requires 2 args"));
                }
                let (shape1, _) = parents[1];
                let result_shape = self.broadcast_shapes(shape0, shape1)?;
                Ok((result_shape, DType::Float))
            }

            // --- Clip ---
            Clip => {
                if parents.len() != 3 {
                    return Err(self.err("Clip requires 3 args (x, lower, upper)"));
                }
                Ok((shape0, dtype0))
            }
        }
    }

    /// 推断高级索引操作的输出形状
    fn infer_indexing_shape(
        &self,
        shape: Dimension,
        indices: &[IndexExpr],
        dtype: DType,
    ) -> FlyRulerResult<(Dimension, DType)> {
        use Dimension::*;
        use IndexExpr::*;

        if indices.is_empty() {
            return Ok((shape, dtype));
        }

        match shape {
            Scalar() => Err(self.err("Cannot index a scalar")),

            Vector(n) => {
                if indices.len() != 1 {
                    return Err(self.err("Vector requires exactly 1 index"));
                }
                match &indices[0] {
                    Single(_) => Ok((Scalar(), dtype)),
                    Slice {
                        start,
                        end,
                        step: _,
                    } => {
                        let s = start.unwrap_or(0);
                        let e = end.unwrap_or(n);
                        Ok((Vector(e - s), dtype))
                    }
                    Array(arr) => Ok((Vector(arr.len()), dtype)),
                    Mask(mask) => {
                        let count = mask.iter().filter(|&&b| b).count();
                        Ok((Vector(count), dtype))
                    }
                    All => Ok((Vector(n), dtype)),
                }
            }

            Matrix(r, c) => {
                match indices.len() {
                    1 => {
                        // 单索引：取行
                        match &indices[0] {
                            Single(_) => Ok((Vector(c), dtype)),
                            Slice {
                                start,
                                end,
                                step: _,
                            } => {
                                let s = start.unwrap_or(0);
                                let e = end.unwrap_or(r);
                                Ok((Matrix(e - s, c), dtype))
                            }
                            Array(arr) => Ok((Matrix(arr.len(), c), dtype)),
                            Mask(mask) => {
                                let count = mask.iter().filter(|&&b| b).count();
                                Ok((Matrix(count, c), dtype))
                            }
                            All => Ok((Matrix(r, c), dtype)),
                        }
                    }
                    2 => {
                        // 双索引：行和列
                        let row_size = self.index_dim_size(r, &indices[0])?;
                        let col_size = self.index_dim_size(c, &indices[1])?;

                        match (row_size, col_size) {
                            (1, 1) => Ok((Scalar(), dtype)),
                            (1, n) => Ok((Vector(n), dtype)),
                            (n, 1) => Ok((Vector(n), dtype)),
                            (m, n) => Ok((Matrix(m, n), dtype)),
                        }
                    }
                    _ => Err(self.err("Matrix supports at most 2 indices")),
                }
            }
        }
    }

    /// 计算索引表达式选择的元素数量
    fn index_dim_size(&self, dim: usize, index: &IndexExpr) -> FlyRulerResult<usize> {
        use IndexExpr::*;
        match index {
            Single(_) => Ok(1),
            Slice { start, end, step } => {
                let s = start.unwrap_or(0);
                let e = end.unwrap_or(dim);
                let st = step.unwrap_or(1).unsigned_abs();
                Ok((e - s).div_ceil(st))
            }
            Array(arr) => Ok(arr.len()),
            Mask(mask) => Ok(mask.iter().filter(|&&b| b).count()),
            All => Ok(dim),
        }
    }

    /// 辅助方法：广播两个形状
    fn broadcast_shapes(&self, shape1: Dimension, shape2: Dimension) -> FlyRulerResult<Dimension> {
        use Dimension::*;

        if shape1 == shape2 {
            return Ok(shape1);
        }

        if shape1 == Scalar() {
            return Ok(shape2);
        }

        if shape2 == Scalar() {
            return Ok(shape1);
        }

        match (shape1, shape2) {
            (Vector(n1), Vector(n2)) => {
                if n1 == n2 {
                    Ok(Vector(n1))
                } else {
                    Err(self.err(&format!(
                        "Cannot broadcast vectors of different sizes: {} vs {}",
                        n1, n2
                    )))
                }
            }
            (Matrix(r1, c1), Matrix(r2, c2)) => {
                if r1 == r2 && c1 == c2 {
                    Ok(Matrix(r1, c1))
                } else {
                    Err(self.err(&format!(
                        "Cannot broadcast matrices of different shapes: ({},{}) vs ({},{})",
                        r1, c1, r2, c2
                    )))
                }
            }
            (Vector(_n), Matrix(_r, _c)) | (Matrix(_r, _c), Vector(_n)) => {
                // 向量与矩阵无法直接广播，需要明确转置
                Err(self.err("Cannot broadcast Vector and Matrix without explicit reshape"))
            }
            (Scalar(), _) | (_, Scalar()) => {
                // 标量已在前面处理
                unreachable!("Scalar cases should be handled before match")
            }
        }
    }

    fn err(&self, msg: &str) -> FlyRulerError {
        FlyRulerError::IrGenerationError {
            message: msg.to_string(),
        }
    }
}

// ==========================================
// 单元测试
// ==========================================

#[cfg(test)]
mod tests {
    use super::*;
    use crate::core::types::Dimension;
    use Dimension::*;

    // 辅助函数：创建测试用的 BlockId 和 PortId
    fn make_block_id(n: u64) -> BlockId {
        slotmap::KeyData::from_ffi(n).into()
    }

    fn make_port_id(n: u64) -> PortId {
        slotmap::KeyData::from_ffi(n).into()
    }

    // ==========================================
    // IrGraph 基础测试
    // ==========================================

    #[test]
    fn test_ir_graph_new() {
        let graph = IrGraph::new();
        assert!(graph.nodes.is_empty());
        assert!(graph.sinks.is_empty());
    }

    #[test]
    fn test_ir_graph_add_source_node() {
        let mut graph = IrGraph::new();
        let block_id = make_block_id(1);
        let port_id = make_port_id(1);

        let id = graph
            .add_node(OpType::Input { block_id, port_id }, vec![], Some(Vector(3)))
            .unwrap();

        assert_eq!(graph.nodes.len(), 1);
        let node = &graph.nodes[id];
        assert_eq!(node.shape, Vector(3));
        assert_eq!(node.dtype, DType::Float);
    }

    #[test]
    fn test_ir_graph_add_constant() {
        let mut graph = IrGraph::new();

        let id = graph
            .add_node(
                OpType::Constant {
                    value: vec![1.0, 2.0, 3.0],
                },
                vec![],
                Some(Vector(3)),
            )
            .unwrap();

        let node = &graph.nodes[id];
        assert_eq!(node.shape, Vector(3));
    }

    // ==========================================
    // 形状推断测试 - 一元运算
    // ==========================================

    #[test]
    fn test_infer_unary_ops_preserve_shape() {
        let mut graph = IrGraph::new();

        // 创建不同形状的输入
        let scalar = graph
            .add_node(
                OpType::Constant { value: vec![1.0] },
                vec![],
                Some(Scalar()),
            )
            .unwrap();
        let vector = graph
            .add_node(
                OpType::Constant {
                    value: vec![1.0, 2.0, 3.0],
                },
                vec![],
                Some(Vector(3)),
            )
            .unwrap();
        let matrix = graph
            .add_node(OpType::Zeros, vec![], Some(Matrix(2, 3)))
            .unwrap();

        // 测试各种一元运算保持形状
        let ops = [
            OpType::Neg,
            OpType::Abs,
            OpType::Sin,
            OpType::Cos,
            OpType::Exp,
            OpType::Log,
            OpType::Sqrt,
            OpType::Square,
            OpType::Sigmoid,
        ];

        for op in ops {
            // Scalar
            let result = graph.add_node(op.clone(), vec![scalar], None).unwrap();
            assert_eq!(graph.nodes[result].shape, Scalar());

            // Vector
            let result = graph.add_node(op.clone(), vec![vector], None).unwrap();
            assert_eq!(graph.nodes[result].shape, Vector(3));

            // Matrix
            let result = graph.add_node(op.clone(), vec![matrix], None).unwrap();
            assert_eq!(graph.nodes[result].shape, Matrix(2, 3));
        }
    }

    // ==========================================
    // 形状推断测试 - 二元运算与广播
    // ==========================================

    #[test]
    fn test_infer_binary_same_shape() {
        let mut graph = IrGraph::new();

        let a = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();
        let b = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();

        let result = graph.add_node(OpType::Add, vec![a, b], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(3));
    }

    #[test]
    fn test_infer_binary_scalar_broadcast() {
        let mut graph = IrGraph::new();

        let scalar = graph
            .add_node(
                OpType::Constant { value: vec![2.0] },
                vec![],
                Some(Scalar()),
            )
            .unwrap();
        let vector = graph
            .add_node(OpType::Ones, vec![], Some(Vector(5)))
            .unwrap();
        let matrix = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(3, 4)))
            .unwrap();

        // Scalar + Vector -> Vector
        let result = graph
            .add_node(OpType::Mul, vec![scalar, vector], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(5));

        // Scalar + Matrix -> Matrix
        let result = graph
            .add_node(OpType::Mul, vec![scalar, matrix], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Matrix(3, 4));
    }

    #[test]
    fn test_infer_binary_shape_mismatch_error() {
        let mut graph = IrGraph::new();

        let vec3 = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();
        let vec5 = graph
            .add_node(OpType::Ones, vec![], Some(Vector(5)))
            .unwrap();

        let result = graph.add_node(OpType::Add, vec![vec3, vec5], None);
        assert!(result.is_err());
    }

    // ==========================================
    // 形状推断测试 - 矩阵乘法
    // ==========================================

    #[test]
    fn test_infer_matmul_matrix_matrix() {
        let mut graph = IrGraph::new();

        let a = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(2, 3)))
            .unwrap();
        let b = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(3, 4)))
            .unwrap();

        let result = graph.add_node(OpType::MatMul, vec![a, b], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Matrix(2, 4));
    }

    #[test]
    fn test_infer_matmul_matrix_vector() {
        let mut graph = IrGraph::new();

        let mat = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(3, 4)))
            .unwrap();
        let vec = graph
            .add_node(OpType::Ones, vec![], Some(Vector(4)))
            .unwrap();

        let result = graph
            .add_node(OpType::MatMul, vec![mat, vec], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(3));
    }

    #[test]
    fn test_infer_matmul_dimension_mismatch_error() {
        let mut graph = IrGraph::new();

        let a = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(2, 3)))
            .unwrap();
        let b = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(4, 5)))
            .unwrap();

        let result = graph.add_node(OpType::MatMul, vec![a, b], None);
        assert!(result.is_err());
    }

    // ==========================================
    // 形状推断测试 - 线性代数运算
    // ==========================================

    #[test]
    fn test_infer_transpose() {
        let mut graph = IrGraph::new();

        let mat = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(2, 3)))
            .unwrap();
        let result = graph.add_node(OpType::Transpose, vec![mat], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Matrix(3, 2));

        // Vector 转置保持不变
        let vec = graph
            .add_node(OpType::Ones, vec![], Some(Vector(5)))
            .unwrap();
        let result = graph.add_node(OpType::Transpose, vec![vec], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(5));
    }

    #[test]
    fn test_infer_dot_product() {
        let mut graph = IrGraph::new();

        let a = graph
            .add_node(OpType::Ones, vec![], Some(Vector(5)))
            .unwrap();
        let b = graph
            .add_node(OpType::Ones, vec![], Some(Vector(5)))
            .unwrap();

        let result = graph.add_node(OpType::Dot, vec![a, b], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Scalar());
    }

    #[test]
    fn test_infer_outer_product() {
        let mut graph = IrGraph::new();

        let a = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();
        let b = graph
            .add_node(OpType::Ones, vec![], Some(Vector(4)))
            .unwrap();

        let result = graph.add_node(OpType::Outer, vec![a, b], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Matrix(3, 4));
    }

    #[test]
    fn test_infer_cross_product() {
        let mut graph = IrGraph::new();

        let a = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();
        let b = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();

        let result = graph.add_node(OpType::Cross, vec![a, b], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(3));
    }

    #[test]
    fn test_infer_cross_product_wrong_dim_error() {
        let mut graph = IrGraph::new();

        let a = graph
            .add_node(OpType::Ones, vec![], Some(Vector(4)))
            .unwrap();
        let b = graph
            .add_node(OpType::Ones, vec![], Some(Vector(4)))
            .unwrap();

        let result = graph.add_node(OpType::Cross, vec![a, b], None);
        assert!(result.is_err());
    }

    #[test]
    fn test_infer_norm() {
        let mut graph = IrGraph::new();

        let vec = graph
            .add_node(OpType::Ones, vec![], Some(Vector(5)))
            .unwrap();
        let result = graph.add_node(OpType::Norm, vec![vec], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Scalar());
    }

    #[test]
    fn test_infer_trace_det() {
        let mut graph = IrGraph::new();

        let mat = graph
            .add_node(OpType::Eye, vec![], Some(Matrix(3, 3)))
            .unwrap();

        let trace = graph.add_node(OpType::Trace, vec![mat], None).unwrap();
        assert_eq!(graph.nodes[trace].shape, Scalar());

        let det = graph.add_node(OpType::Det, vec![mat], None).unwrap();
        assert_eq!(graph.nodes[det].shape, Scalar());
    }

    #[test]
    fn test_infer_inv() {
        let mut graph = IrGraph::new();

        let mat = graph
            .add_node(OpType::Eye, vec![], Some(Matrix(4, 4)))
            .unwrap();
        let result = graph.add_node(OpType::Inv, vec![mat], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Matrix(4, 4));
    }

    #[test]
    fn test_infer_inv_non_square_error() {
        let mut graph = IrGraph::new();

        let mat = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(2, 3)))
            .unwrap();
        let result = graph.add_node(OpType::Inv, vec![mat], None);
        assert!(result.is_err());
    }

    // ==========================================
    // 形状推断测试 - 数组操作
    // ==========================================

    #[test]
    fn test_infer_reshape() {
        let mut graph = IrGraph::new();

        let vec = graph
            .add_node(OpType::Ones, vec![], Some(Vector(12)))
            .unwrap();

        let result = graph
            .add_node(
                OpType::Reshape {
                    new_shape: vec![3, 4],
                },
                vec![vec],
                None,
            )
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Matrix(3, 4));
    }

    #[test]
    fn test_infer_flatten() {
        let mut graph = IrGraph::new();

        let mat = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(3, 4)))
            .unwrap();
        let result = graph.add_node(OpType::Flatten, vec![mat], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(12));
    }

    #[test]
    fn test_infer_concat() {
        let mut graph = IrGraph::new();

        let a = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(2, 3)))
            .unwrap();
        let b = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(2, 4)))
            .unwrap();

        // 沿列拼接
        let result = graph
            .add_node(OpType::Concat { axis: Axis::Col }, vec![a, b], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Matrix(2, 7));
    }

    #[test]
    fn test_infer_squeeze() {
        let mut graph = IrGraph::new();

        // Matrix(1, n) -> Vector(n)
        let mat = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(1, 5)))
            .unwrap();
        let result = graph
            .add_node(OpType::Squeeze { axis: None }, vec![mat], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(5));

        // Matrix(n, 1) -> Vector(n)
        let mat2 = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(5, 1)))
            .unwrap();
        let result2 = graph
            .add_node(OpType::Squeeze { axis: None }, vec![mat2], None)
            .unwrap();
        assert_eq!(graph.nodes[result2].shape, Vector(5));
    }

    #[test]
    fn test_infer_unsqueeze() {
        let mut graph = IrGraph::new();

        let vec = graph
            .add_node(OpType::Ones, vec![], Some(Vector(5)))
            .unwrap();

        // 在 axis=0 扩展 -> Matrix(1, 5)
        let result = graph
            .add_node(OpType::Unsqueeze { axis: 0 }, vec![vec], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Matrix(1, 5));
    }

    #[test]
    fn test_infer_diag() {
        let mut graph = IrGraph::new();

        // Vector -> 对角矩阵
        let vec = graph
            .add_node(OpType::Ones, vec![], Some(Vector(4)))
            .unwrap();
        let result = graph
            .add_node(OpType::Diag { k: 0 }, vec![vec], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Matrix(4, 4));

        // 方阵 -> 对角向量
        let mat = graph
            .add_node(OpType::Eye, vec![], Some(Matrix(3, 3)))
            .unwrap();
        let result = graph
            .add_node(OpType::Diag { k: 0 }, vec![mat], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(3));
    }

    // ==========================================
    // 形状推断测试 - 聚合操作
    // ==========================================

    #[test]
    fn test_infer_sum_full() {
        let mut graph = IrGraph::new();

        let mat = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(3, 4)))
            .unwrap();

        // 全局 sum -> Scalar
        let result = graph
            .add_node(OpType::Sum { axis: None }, vec![mat], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Scalar());
    }

    #[test]
    fn test_infer_sum_axis() {
        let mut graph = IrGraph::new();

        let mat = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(3, 4)))
            .unwrap();

        // 沿行 sum -> Vector(列数)
        let result = graph
            .add_node(
                OpType::Sum {
                    axis: Some(Axis::Row),
                },
                vec![mat],
                None,
            )
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(4));

        // 沿列 sum -> Vector(行数)
        let result = graph
            .add_node(
                OpType::Sum {
                    axis: Some(Axis::Col),
                },
                vec![mat],
                None,
            )
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(3));
    }

    #[test]
    fn test_infer_argmax_argmin() {
        let mut graph = IrGraph::new();

        let vec = graph
            .add_node(OpType::Ones, vec![], Some(Vector(5)))
            .unwrap();

        // argmax/argmin 返回 Scalar
        let result = graph
            .add_node(OpType::ArgMax { axis: None }, vec![vec], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Scalar());
    }

    // ==========================================
    // 形状推断测试 - 逻辑运算
    // ==========================================

    #[test]
    fn test_infer_comparison() {
        let mut graph = IrGraph::new();

        let a = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();
        let b = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();

        let result = graph.add_node(OpType::Gt, vec![a, b], None).unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(3));
        assert_eq!(graph.nodes[result].dtype, DType::Bool);
    }

    #[test]
    fn test_infer_logical_ops() {
        let mut graph = IrGraph::new();

        // 创建 bool 类型的节点（通过比较得到）
        let a = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();
        let b = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();
        let cond_a = graph.add_node(OpType::Gt, vec![a, b], None).unwrap();
        let cond_b = graph.add_node(OpType::Lt, vec![a, b], None).unwrap();

        // And
        let result = graph
            .add_node(OpType::And, vec![cond_a, cond_b], None)
            .unwrap();
        assert_eq!(graph.nodes[result].dtype, DType::Bool);

        // Not
        let result = graph.add_node(OpType::Not, vec![cond_a], None).unwrap();
        assert_eq!(graph.nodes[result].dtype, DType::Bool);
    }

    #[test]
    fn test_infer_if_else() {
        let mut graph = IrGraph::new();

        // 条件必须是 Bool 类型，通过比较操作获得
        let a = graph
            .add_node(OpType::Ones, vec![], Some(Scalar()))
            .unwrap();
        let b = graph
            .add_node(OpType::Zeros, vec![], Some(Scalar()))
            .unwrap();
        let cond = graph.add_node(OpType::Gt, vec![a, b], None).unwrap();

        let true_val = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();
        let false_val = graph
            .add_node(OpType::Zeros, vec![], Some(Vector(3)))
            .unwrap();

        let result = graph
            .add_node(OpType::IfElse, vec![cond, true_val, false_val], None)
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(3));
    }

    // ==========================================
    // 形状推断测试 - 特殊操作
    // ==========================================

    #[test]
    fn test_infer_stop_gradient() {
        let mut graph = IrGraph::new();

        let input = graph
            .add_node(OpType::Ones, vec![], Some(Matrix(3, 4)))
            .unwrap();
        let result = graph
            .add_node(OpType::StopGradient, vec![input], None)
            .unwrap();

        // StopGradient 保持形状和类型
        assert_eq!(graph.nodes[result].shape, Matrix(3, 4));
        assert_eq!(graph.nodes[result].dtype, DType::Float);
    }

    #[test]
    fn test_infer_polyval() {
        let mut graph = IrGraph::new();

        let x = graph
            .add_node(OpType::Ones, vec![], Some(Vector(5)))
            .unwrap();
        let result = graph
            .add_node(
                OpType::PolyVal {
                    coeffs: vec![1.0, 2.0, 3.0],
                },
                vec![x],
                None,
            )
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(5));
    }

    #[test]
    fn test_infer_interp1d() {
        let mut graph = IrGraph::new();

        let x = graph
            .add_node(OpType::Ones, vec![], Some(Vector(10)))
            .unwrap();

        let result = graph
            .add_node(
                OpType::Interp1D {
                    method: InterpMethod::Linear,
                    xp: vec![0.0, 1.0, 2.0],
                    fp: vec![0.0, 1.0, 4.0],
                    extrapolate: false,
                },
                vec![x],
                None,
            )
            .unwrap();
        assert_eq!(graph.nodes[result].shape, Vector(10));
    }

    // ==========================================
    // Sink 节点测试
    // ==========================================

    #[test]
    fn test_sink_nodes_recorded() {
        let mut graph = IrGraph::new();
        let block_id = make_block_id(1);
        let port_id = make_port_id(1);

        let input = graph
            .add_node(OpType::Ones, vec![], Some(Vector(3)))
            .unwrap();

        // 创建 Output sink
        let output = graph
            .add_node(
                OpType::Output { block_id, port_id },
                vec![input],
                Some(Vector(3)),
            )
            .unwrap();

        assert_eq!(graph.sinks.len(), 1);
        assert_eq!(graph.sinks[0], output);
    }

    // ==========================================
    // IndexExpr 和 InterpMethod 测试
    // ==========================================

    #[test]
    fn test_index_expr_variants() {
        let single = IndexExpr::Single(5);
        let slice = IndexExpr::Slice {
            start: Some(0),
            end: Some(10),
            step: Some(2),
        };
        let array = IndexExpr::Array(vec![0, 2, 4]);
        let mask = IndexExpr::Mask(vec![true, false, true]);
        let all = IndexExpr::All;

        // 确保可以创建和比较
        assert_eq!(single, IndexExpr::Single(5));
        assert_ne!(slice, all);
        assert_eq!(array, IndexExpr::Array(vec![0, 2, 4]));
        assert_eq!(mask, IndexExpr::Mask(vec![true, false, true]));
    }

    #[test]
    fn test_interp_method_variants() {
        assert_eq!(InterpMethod::Linear, InterpMethod::Linear);
        assert_ne!(InterpMethod::Linear, InterpMethod::Nearest);
        assert_ne!(InterpMethod::Nearest, InterpMethod::ZeroOrder);
    }

    #[test]
    fn test_axis_enum() {
        assert_eq!(Axis::Row as usize, 0);
        assert_eq!(Axis::Col as usize, 1);
    }
}
