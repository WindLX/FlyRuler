//! Rust-native symbolic computation API.
//!
//! This module provides the `Symbol` struct which wraps IR signal IDs and provides
//! a fluent API for building computation graphs in pure Rust code.

use crate::error::FlyRulerResult;
use crate::ir::tracer::with_tracer;
use crate::ir::{Axis, IndexExpr, InterpMethod, OpType};
use crate::model::SymbolId;
use crate::model::types::Dimension;

/// A symbolic signal in the computation graph.
///
/// Wraps a `SymbolId` and provides methods for building computation graphs
/// through operator overloading and method calls. This is the Rust-native version,
/// with `PySymbol` serving as a thin Python wrapper around this type.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Symbol {
    /// The ID of the underlying IR signal
    pub(crate) id: SymbolId,
}

impl Symbol {
    /// Creates a new Symbol from an existing SymbolId.
    pub fn new(id: SymbolId) -> Self {
        Self { id }
    }

    /// Returns the underlying SymbolId.
    pub fn id(&self) -> SymbolId {
        self.id
    }

    // ==========================================
    // Source creation methods
    // ==========================================

    /// Creates a zeros tensor with the specified shape.
    pub fn zeros(shape: Dimension) -> FlyRulerResult<Self> {
        let id = with_tracer(|t| t.create_zeros(shape))?;
        Ok(Self { id })
    }

    /// Creates a ones tensor with the specified shape.
    pub fn ones(shape: Dimension) -> FlyRulerResult<Self> {
        let id = with_tracer(|t| t.create_ones(shape))?;
        Ok(Self { id })
    }

    /// Creates an identity matrix of size n×n.
    pub fn eye(n: usize) -> FlyRulerResult<Self> {
        let id = with_tracer(|t| t.create_eye(n))?;
        Ok(Self { id })
    }

    /// Creates a constant scalar.
    pub fn scalar(value: f64) -> FlyRulerResult<Self> {
        let id = with_tracer(|t| t.create_scalar(value))?;
        Ok(Self { id })
    }

    /// Creates a constant from values.
    pub fn constant(values: Vec<f64>) -> FlyRulerResult<Self> {
        let id = with_tracer(|t| t.create_constant(values))?;
        Ok(Self { id })
    }

    // ==========================================
    // Basic arithmetic operations
    // ==========================================

    /// Addition: self + other
    pub fn add(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Add, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    /// Subtraction: self - other
    pub fn sub(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Sub, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    /// Multiplication: self * other
    pub fn mul(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Mul, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    /// Division: self / other
    pub fn div(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Div, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    /// Power: self ** other
    pub fn pow(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Pow, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    /// Negation: -self
    pub fn neg(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Neg, vec![self.id]))?;
        Ok(Symbol { id })
    }

    /// Matrix multiplication: self @ other
    pub fn matmul(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::MatMul, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Trigonometric functions
    // ==========================================

    pub fn sin(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Sin, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn cos(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Cos, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn tan(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Tan, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn asin(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Asin, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn acos(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Acos, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn atan(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Atan, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn sinh(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Sinh, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn cosh(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Cosh, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn tanh(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Tanh, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn asinh(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Asinh, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn acosh(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Acosh, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn atanh(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Atanh, vec![self.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Exponential and logarithmic functions
    // ==========================================

    pub fn exp(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Exp, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn log(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Log, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn exp2(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Exp2, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn log2(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Log2, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn log10(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Log10, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn expm1(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Expm1, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn log1p(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Log1p, vec![self.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Basic numeric functions
    // ==========================================

    pub fn sqrt(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Sqrt, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn abs(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Abs, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn sign(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Sign, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn floor(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Floor, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn ceil(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Ceil, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn round(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Round, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn square(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Square, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn reciprocal(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Reciprocal, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn rsqrt(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Rsqrt, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn radians(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Radians, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn degrees(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Degrees, vec![self.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Special functions
    // ==========================================

    pub fn erf(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Erf, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn erfc(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Erfc, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn sigmoid(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Sigmoid, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn softplus(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Softplus, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn relu(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Relu, vec![self.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Linear algebra operations
    // ==========================================

    pub fn transpose(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Transpose, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn dot(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Dot, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn cross(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Cross, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn norm(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Norm, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn hadamard(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Hadamard, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn outer(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Outer, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn inner(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Inner, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn trace(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Trace, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn det(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Det, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn inv(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Inv, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn solve(&self, b: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Solve, vec![self.id, b.id]))?;
        Ok(Symbol { id })
    }

    pub fn cholesky(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Cholesky, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn qr(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::QR, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn eig(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Eig, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn svd(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Svd, vec![self.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Array operations
    // ==========================================

    pub fn reshape(&self, new_shape: Vec<usize>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Reshape { new_shape }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn flatten(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Flatten, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn concatenate(&self, other: &Symbol, axis: Axis) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Concat { axis }, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn slice(&self, axis: Axis, start: usize, end: usize) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Slice { axis, start, end }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn diag(&self, k: i32) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Diag { k }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn tril(&self, k: i32) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Tril { k }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn triu(&self, k: i32) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Triu { k }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn squeeze(&self, axis: Option<usize>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Squeeze { axis }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn unsqueeze(&self, axis: usize) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Unsqueeze { axis }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn tile(&self, reps: Vec<usize>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Tile { reps }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Aggregation operations
    // ==========================================

    pub fn sum(&self, axis: Option<Axis>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Sum { axis }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn prod(&self, axis: Option<Axis>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Prod { axis }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn mean(&self, axis: Option<Axis>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Mean { axis }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn reduce_max(&self, axis: Option<Axis>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::ReduceMax { axis }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn reduce_min(&self, axis: Option<Axis>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::ReduceMin { axis }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn argmax(&self, axis: Option<Axis>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::ArgMax { axis }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn argmin(&self, axis: Option<Axis>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::ArgMin { axis }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Comparison operations
    // ==========================================

    pub fn eq(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Eq, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn ne(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Neq, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn lt(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Lt, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn le(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Le, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn gt(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Gt, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn ge(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Ge, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Logical operations
    // ==========================================

    pub fn and(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::And, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn or(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Or, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn not(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Not, vec![self.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Min/Max/Clip
    // ==========================================

    pub fn max(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Max, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn min(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Min, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    pub fn clip(&self, lower: &Symbol, upper: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Clip, vec![self.id, lower.id, upper.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Polynomial and special binary functions
    // ==========================================

    pub fn polyval(&self, coeffs: Vec<f64>) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Polyval { coeffs }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    pub fn atan2(&self, other: &Symbol) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::Atan2, vec![self.id, other.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Indexing operations - Get
    // ==========================================

    /// Single index get: array[index]
    pub fn get_single(&self, index: usize) -> FlyRulerResult<Symbol> {
        let indices = vec![IndexExpr::Single(index)];
        let id = with_tracer(|t| t.create_op(OpType::GetAt { indices }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    /// Slice get: array[start:end:step]
    pub fn get_slice(
        &self,
        start: Option<usize>,
        end: Option<usize>,
        step: Option<isize>,
    ) -> FlyRulerResult<Symbol> {
        let indices = vec![IndexExpr::Slice { start, end, step }];
        let id = with_tracer(|t| t.create_op(OpType::GetAt { indices }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    /// Fancy indexing get: array[indices]
    pub fn get_indices(&self, indices: Vec<usize>) -> FlyRulerResult<Symbol> {
        let idx_exprs = vec![IndexExpr::Array(indices)];
        let id = with_tracer(|t| t.create_op(OpType::GetAt { indices: idx_exprs }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    /// Boolean mask get: array[mask]
    pub fn get_mask(&self, mask: Vec<bool>) -> FlyRulerResult<Symbol> {
        let idx_exprs = vec![IndexExpr::Mask(mask)];
        let id = with_tracer(|t| t.create_op(OpType::GetAt { indices: idx_exprs }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    /// 2D indexing get: array[row_start:row_end, col_start:col_end]
    pub fn get_2d(
        &self,
        row_start: Option<usize>,
        row_end: Option<usize>,
        col_start: Option<usize>,
        col_end: Option<usize>,
    ) -> FlyRulerResult<Symbol> {
        let indices = vec![
            IndexExpr::Slice {
                start: row_start,
                end: row_end,
                step: None,
            },
            IndexExpr::Slice {
                start: col_start,
                end: col_end,
                step: None,
            },
        ];
        let id = with_tracer(|t| t.create_op(OpType::GetAt { indices }, vec![self.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Indexing operations - Update (functional)
    // ==========================================

    /// Single index update: returns new array with value at index updated
    pub fn update_single(&self, index: usize, value: &Symbol) -> FlyRulerResult<Symbol> {
        let indices = vec![IndexExpr::Single(index)];
        let id =
            with_tracer(|t| t.create_op(OpType::UpdateAt { indices }, vec![self.id, value.id]))?;
        Ok(Symbol { id })
    }

    /// Slice update: returns new array with slice updated
    pub fn update_slice(
        &self,
        start: Option<usize>,
        end: Option<usize>,
        step: Option<isize>,
        value: &Symbol,
    ) -> FlyRulerResult<Symbol> {
        let indices = vec![IndexExpr::Slice { start, end, step }];
        let id =
            with_tracer(|t| t.create_op(OpType::UpdateAt { indices }, vec![self.id, value.id]))?;
        Ok(Symbol { id })
    }

    /// Fancy indexing update: returns new array with multiple indices updated
    pub fn update_indices(&self, indices: Vec<usize>, value: &Symbol) -> FlyRulerResult<Symbol> {
        let idx_exprs = vec![IndexExpr::Array(indices)];
        let id = with_tracer(|t| {
            t.create_op(
                OpType::UpdateAt { indices: idx_exprs },
                vec![self.id, value.id],
            )
        })?;
        Ok(Symbol { id })
    }

    /// Boolean mask update: returns new array with masked positions updated
    pub fn update_mask(&self, mask: Vec<bool>, value: &Symbol) -> FlyRulerResult<Symbol> {
        let idx_exprs = vec![IndexExpr::Mask(mask)];
        let id = with_tracer(|t| {
            t.create_op(
                OpType::UpdateAt { indices: idx_exprs },
                vec![self.id, value.id],
            )
        })?;
        Ok(Symbol { id })
    }

    /// 2D indexing update: returns new array with 2D region updated
    pub fn update_2d(
        &self,
        row_start: Option<usize>,
        row_end: Option<usize>,
        col_start: Option<usize>,
        col_end: Option<usize>,
        value: &Symbol,
    ) -> FlyRulerResult<Symbol> {
        let indices = vec![
            IndexExpr::Slice {
                start: row_start,
                end: row_end,
                step: None,
            },
            IndexExpr::Slice {
                start: col_start,
                end: col_end,
                step: None,
            },
        ];
        let id =
            with_tracer(|t| t.create_op(OpType::UpdateAt { indices }, vec![self.id, value.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Indexing operations - Add (functional)
    // ==========================================

    /// Single index add: returns new array with value added at index
    pub fn add_single(&self, index: usize, value: &Symbol) -> FlyRulerResult<Symbol> {
        let indices = vec![IndexExpr::Single(index)];
        let id = with_tracer(|t| t.create_op(OpType::AddAt { indices }, vec![self.id, value.id]))?;
        Ok(Symbol { id })
    }

    /// Slice add: returns new array with value added to slice
    pub fn add_slice(
        &self,
        start: Option<usize>,
        end: Option<usize>,
        step: Option<isize>,
        value: &Symbol,
    ) -> FlyRulerResult<Symbol> {
        let indices = vec![IndexExpr::Slice { start, end, step }];
        let id = with_tracer(|t| t.create_op(OpType::AddAt { indices }, vec![self.id, value.id]))?;
        Ok(Symbol { id })
    }

    /// Fancy indexing add: returns new array with value added to multiple indices
    pub fn add_indices(&self, indices: Vec<usize>, value: &Symbol) -> FlyRulerResult<Symbol> {
        let idx_exprs = vec![IndexExpr::Array(indices)];
        let id = with_tracer(|t| {
            t.create_op(
                OpType::AddAt { indices: idx_exprs },
                vec![self.id, value.id],
            )
        })?;
        Ok(Symbol { id })
    }

    /// Boolean mask add: returns new array with value added to masked positions
    pub fn add_mask(&self, mask: Vec<bool>, value: &Symbol) -> FlyRulerResult<Symbol> {
        let idx_exprs = vec![IndexExpr::Mask(mask)];
        let id = with_tracer(|t| {
            t.create_op(
                OpType::AddAt { indices: idx_exprs },
                vec![self.id, value.id],
            )
        })?;
        Ok(Symbol { id })
    }

    /// 2D indexing add: returns new array with value added to 2D region
    pub fn add_2d(
        &self,
        row_start: Option<usize>,
        row_end: Option<usize>,
        col_start: Option<usize>,
        col_end: Option<usize>,
        value: &Symbol,
    ) -> FlyRulerResult<Symbol> {
        let indices = vec![
            IndexExpr::Slice {
                start: row_start,
                end: row_end,
                step: None,
            },
            IndexExpr::Slice {
                start: col_start,
                end: col_end,
                step: None,
            },
        ];
        let id = with_tracer(|t| t.create_op(OpType::AddAt { indices }, vec![self.id, value.id]))?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Interpolation operations
    // ==========================================

    /// 1D linear interpolation
    pub fn interp1d(
        &self,
        xp: Vec<f64>,
        fp: Vec<f64>,
        method: InterpMethod,
        extrapolate: bool,
    ) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| {
            t.create_op(
                OpType::Interp1D {
                    xp,
                    fp,
                    method,
                    extrapolate,
                },
                vec![self.id],
            )
        })?;
        Ok(Symbol { id })
    }

    /// N-D grid interpolation
    pub fn interp_nd(
        &self,
        grid_points: Vec<Vec<f64>>,
        values: Vec<f64>,
        method: InterpMethod,
        extrapolate: bool,
    ) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| {
            t.create_op(
                OpType::InterpND {
                    grid_points,
                    values,
                    method,
                    extrapolate,
                },
                vec![self.id],
            )
        })?;
        Ok(Symbol { id })
    }

    /// 1D lookup table (optimized for uniform grid)
    pub fn lookup_table_1d(
        &self,
        x_min: f64,
        x_max: f64,
        values: Vec<f64>,
    ) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| {
            t.create_op(
                OpType::LookupTable1D {
                    x_min,
                    x_max,
                    values,
                },
                vec![self.id],
            )
        })?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Conditional operations
    // ==========================================

    /// Conditional selection: if condition then true_val else false_val
    pub fn if_else(
        condition: &Symbol,
        true_val: &Symbol,
        false_val: &Symbol,
    ) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| {
            t.create_op(
                OpType::IfElse,
                vec![condition.id, true_val.id, false_val.id],
            )
        })?;
        Ok(Symbol { id })
    }

    // ==========================================
    // Gradient control
    // ==========================================

    /// Stop gradient propagation (identity in forward, zero gradient in backward)
    pub fn stop_gradient(&self) -> FlyRulerResult<Symbol> {
        let id = with_tracer(|t| t.create_op(OpType::StopGradient, vec![self.id]))?;
        Ok(Symbol { id })
    }
}

// ==========================================
// Rust operator overloading (std::ops traits)
// ==========================================

use std::ops::{Add, Div, Mul, Neg, Sub};

impl Add for Symbol {
    type Output = FlyRulerResult<Symbol>;

    fn add(self, rhs: Self) -> Self::Output {
        Symbol::add(&self, &rhs)
    }
}

impl Sub for Symbol {
    type Output = FlyRulerResult<Symbol>;

    fn sub(self, rhs: Self) -> Self::Output {
        Symbol::sub(&self, &rhs)
    }
}

impl Mul for Symbol {
    type Output = FlyRulerResult<Symbol>;

    fn mul(self, rhs: Self) -> Self::Output {
        Symbol::mul(&self, &rhs)
    }
}

impl Div for Symbol {
    type Output = FlyRulerResult<Symbol>;

    fn div(self, rhs: Self) -> Self::Output {
        Symbol::div(&self, &rhs)
    }
}

impl Neg for Symbol {
    type Output = FlyRulerResult<Symbol>;

    fn neg(self) -> Self::Output {
        Symbol::neg(&self)
    }
}

// ==========================================
// Symbol group for organizing multiple symbols
// ==========================================

use std::collections::HashMap;

/// A group of named symbols.
///
/// Used to organize input signals, state variables, and parameters
/// in block computation functions.
#[derive(Debug, Clone, Default)]
pub struct SymbolGroup {
    symbols: HashMap<String, Symbol>,
}

impl SymbolGroup {
    /// Creates a new empty symbol group.
    pub fn new() -> Self {
        Self {
            symbols: HashMap::new(),
        }
    }

    /// Creates a symbol group from a HashMap.
    pub fn from_map(symbols: HashMap<String, Symbol>) -> Self {
        Self { symbols }
    }

    /// Inserts a named symbol into the group.
    pub fn insert(&mut self, name: String, symbol: Symbol) {
        self.symbols.insert(name, symbol);
    }

    /// Gets a symbol by name.
    pub fn get(&self, name: &str) -> Option<&Symbol> {
        self.symbols.get(name)
    }

    /// Gets a mutable reference to a symbol by name.
    pub fn get_mut(&mut self, name: &str) -> Option<&mut Symbol> {
        self.symbols.get_mut(name)
    }

    /// Returns true if the group contains a symbol with the given name.
    pub fn contains(&self, name: &str) -> bool {
        self.symbols.contains_key(name)
    }

    /// Returns the number of symbols in the group.
    pub fn len(&self) -> usize {
        self.symbols.len()
    }

    /// Returns true if the group is empty.
    pub fn is_empty(&self) -> bool {
        self.symbols.is_empty()
    }

    /// Returns an iterator over the symbol names.
    pub fn keys(&self) -> impl Iterator<Item = &String> {
        self.symbols.keys()
    }

    /// Returns an iterator over the symbols.
    pub fn values(&self) -> impl Iterator<Item = &Symbol> {
        self.symbols.values()
    }

    /// Returns an iterator over (name, symbol) pairs.
    pub fn iter(&self) -> impl Iterator<Item = (&String, &Symbol)> {
        self.symbols.iter()
    }

    /// Consumes the group and returns the inner HashMap.
    pub fn into_inner(self) -> HashMap<String, Symbol> {
        self.symbols
    }

    /// Returns a reference to the inner HashMap.
    pub fn inner(&self) -> &HashMap<String, Symbol> {
        &self.symbols
    }
}
