//! Python bindings for symbolic computation.
//!
//! This module provides Python classes and methods for symbolic execution during block compilation.
//! The `PySymbol` struct wraps IR signal IDs and provides methods for building computation graphs.

use pyo3::basic::CompareOp;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use crate::core::ids::SignalId;
use crate::core::ir::{Axis, IndexExpr, InterpMethod, OpType};
use crate::core::tracer::with_tracer;

/// A symbolic signal wrapper for IR operations.
///
/// Represents a signal in the computation graph during symbolic tracing.
/// Provides Python magic methods for arithmetic, comparison, and algebraic operations.
#[pyclass]
#[derive(Clone)]
pub struct PySymbol {
    /// The ID of the underlying IR signal
    pub id: SignalId,
}

#[pymethods]
impl PySymbol {
    // ==========================================
    // 基础算术运算
    // ==========================================

    fn __add__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Add, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn __sub__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Sub, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn __mul__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Mul, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn __truediv__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Div, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn __pow__(&self, other: &PySymbol, _modulo: Option<&PySymbol>) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Pow, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn __neg__(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Neg, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn __matmul__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::MatMul, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 三角函数和双曲函数
    // ==========================================

    fn sin(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Sin, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn cos(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Cos, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn tan(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Tan, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn asin(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Asin, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn acos(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Acos, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn sinh(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Sinh, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn cosh(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Cosh, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn tanh(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Tanh, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 指数和对数
    // ==========================================

    fn exp(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Exp, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn log(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Log, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 基础数值函数
    // ==========================================

    fn sqrt(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Sqrt, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn abs(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Abs, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn sign(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Sign, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn radians(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Radians, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn degrees(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Degrees, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn exp2(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Exp2, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn expm1(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Expm1, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn log2(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Log2, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn log10(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Log10, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn log1p(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Log1p, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn floor(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Floor, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn ceil(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Ceil, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn round(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Round, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn erf(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Erf, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn erfc(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Erfc, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn sigmoid(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Sigmoid, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn softplus(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Softplus, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn relu(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Relu, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn square(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Square, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn reciprocal(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Reciprocal, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn rsqrt(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Rsqrt, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn asinh(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Asinh, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn acosh(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Acosh, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn atanh(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Atanh, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn atan(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Atan, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 线性代数操作
    // ==========================================

    fn transpose(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Transpose, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn dot(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Dot, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn cross(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Cross, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn norm(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Norm, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn hadamard(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Hadamard, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn outer(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Outer, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn inner(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Inner, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn trace(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Trace, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn det(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Det, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn inv(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Inv, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn solve(&self, b: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Solve, vec![self.id, b.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn cholesky(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Cholesky, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn qr(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::QR, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn eig(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Eig, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn svd(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Svd, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 数组操作
    // ==========================================

    fn reshape(&self, new_shape: Vec<usize>) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Reshape { new_shape }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn flatten(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Flatten, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn concatenate(&self, other: &PySymbol, axis: i32) -> PyResult<PySymbol> {
        let axis = match axis {
            0 => Axis::Row,
            1 => Axis::Col,
            _ => return Err(PyValueError::new_err("axis must be 0 or 1")),
        };

        let new_id =
            with_tracer(|t| t.create_op(OpType::Concat { axis }, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn slice(&self, axis: i32, start: usize, end: usize) -> PyResult<PySymbol> {
        let axis = match axis {
            0 => Axis::Row,
            1 => Axis::Col,
            _ => return Err(PyValueError::new_err("axis must be 0 or 1")),
        };

        let new_id =
            with_tracer(|t| t.create_op(OpType::Slice { axis, start, end }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 索引获取操作
    // ==========================================

    /// Python [] 操作符 - 支持整数索引
    fn __getitem__(&self, index: usize) -> PyResult<PySymbol> {
        let idx_exprs = vec![IndexExpr::Single(index)];
        let new_id =
            with_tracer(|t| t.create_op(OpType::GetAt { indices: idx_exprs }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 单索引获取 - 获取指定位置的元素
    fn get_single(&self, index: usize) -> PyResult<PySymbol> {
        let idx_exprs = vec![IndexExpr::Single(index)];
        let new_id =
            with_tracer(|t| t.create_op(OpType::GetAt { indices: idx_exprs }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 切片获取 - 获取指定范围的元素
    fn get_slice(
        &self,
        start: Option<usize>,
        end: Option<usize>,
        step: Option<isize>,
    ) -> PyResult<PySymbol> {
        let idx_exprs = vec![IndexExpr::Slice { start, end, step }];
        let new_id =
            with_tracer(|t| t.create_op(OpType::GetAt { indices: idx_exprs }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 花式索引获取 - 使用整数数组获取多个元素
    fn get_indices(&self, indices: Vec<usize>) -> PyResult<PySymbol> {
        let idx_exprs = vec![IndexExpr::Array(indices)];
        let new_id =
            with_tracer(|t| t.create_op(OpType::GetAt { indices: idx_exprs }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 布尔掩码获取 - 使用布尔数组获取元素
    fn get_mask(&self, mask: Vec<bool>) -> PyResult<PySymbol> {
        let idx_exprs = vec![IndexExpr::Mask(mask)];
        let new_id =
            with_tracer(|t| t.create_op(OpType::GetAt { indices: idx_exprs }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 2D 索引获取 - 支持行列分别索引
    fn get_2d(
        &self,
        row_start: Option<usize>,
        row_end: Option<usize>,
        col_start: Option<usize>,
        col_end: Option<usize>,
    ) -> PyResult<PySymbol> {
        let idx_exprs = vec![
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
        let new_id =
            with_tracer(|t| t.create_op(OpType::GetAt { indices: idx_exprs }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 索引更新操作 (纯函数式, 返回新数组)
    // ==========================================

    /// 单索引更新 - 返回新数组，在指定位置更新值
    fn update_single(&self, index: usize, value: &PySymbol) -> PyResult<PySymbol> {
        let indices = vec![IndexExpr::Single(index)];
        let new_id =
            with_tracer(|t| t.create_op(OpType::UpdateAt { indices }, vec![self.id, value.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 切片更新 - 返回新数组，在指定范围更新值
    fn update_slice(
        &self,
        start: Option<usize>,
        end: Option<usize>,
        step: Option<isize>,
        value: &PySymbol,
    ) -> PyResult<PySymbol> {
        let indices = vec![IndexExpr::Slice { start, end, step }];
        let new_id =
            with_tracer(|t| t.create_op(OpType::UpdateAt { indices }, vec![self.id, value.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 花式索引更新 - 返回新数组，在多个位置更新值
    fn update_indices(&self, indices: Vec<usize>, value: &PySymbol) -> PyResult<PySymbol> {
        let idx_exprs = vec![IndexExpr::Array(indices)];
        let new_id = with_tracer(|t| {
            t.create_op(
                OpType::UpdateAt { indices: idx_exprs },
                vec![self.id, value.id],
            )
        })?;
        Ok(PySymbol { id: new_id })
    }

    /// 布尔掩码更新 - 返回新数组，在掩码为 True 的位置更新值
    fn update_mask(&self, mask: Vec<bool>, value: &PySymbol) -> PyResult<PySymbol> {
        let idx_exprs = vec![IndexExpr::Mask(mask)];
        let new_id = with_tracer(|t| {
            t.create_op(
                OpType::UpdateAt { indices: idx_exprs },
                vec![self.id, value.id],
            )
        })?;
        Ok(PySymbol { id: new_id })
    }

    /// 2D 索引更新 - 返回新数组，在指定行列范围更新值
    fn update_2d(
        &self,
        row_start: Option<usize>,
        row_end: Option<usize>,
        col_start: Option<usize>,
        col_end: Option<usize>,
        value: &PySymbol,
    ) -> PyResult<PySymbol> {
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
        let new_id =
            with_tracer(|t| t.create_op(OpType::UpdateAt { indices }, vec![self.id, value.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 索引累加操作 (纯函数式, 返回新数组)
    // ==========================================

    /// 单索引累加 - 返回新数组，在指定位置累加值
    fn add_single(&self, index: usize, value: &PySymbol) -> PyResult<PySymbol> {
        let indices = vec![IndexExpr::Single(index)];
        let new_id =
            with_tracer(|t| t.create_op(OpType::AddAt { indices }, vec![self.id, value.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 切片累加 - 返回新数组，在指定范围累加值
    fn add_slice(
        &self,
        start: Option<usize>,
        end: Option<usize>,
        step: Option<isize>,
        value: &PySymbol,
    ) -> PyResult<PySymbol> {
        let indices = vec![IndexExpr::Slice { start, end, step }];
        let new_id =
            with_tracer(|t| t.create_op(OpType::AddAt { indices }, vec![self.id, value.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 花式索引累加 - 返回新数组，在多个位置累加值
    fn add_indices(&self, indices: Vec<usize>, value: &PySymbol) -> PyResult<PySymbol> {
        let idx_exprs = vec![IndexExpr::Array(indices)];
        let new_id = with_tracer(|t| {
            t.create_op(
                OpType::AddAt { indices: idx_exprs },
                vec![self.id, value.id],
            )
        })?;
        Ok(PySymbol { id: new_id })
    }

    /// 布尔掩码累加 - 返回新数组，在掩码为 True 的位置累加值
    fn add_mask(&self, mask: Vec<bool>, value: &PySymbol) -> PyResult<PySymbol> {
        let idx_exprs = vec![IndexExpr::Mask(mask)];
        let new_id = with_tracer(|t| {
            t.create_op(
                OpType::AddAt { indices: idx_exprs },
                vec![self.id, value.id],
            )
        })?;
        Ok(PySymbol { id: new_id })
    }

    /// 2D 索引累加 - 返回新数组，在指定行列范围累加值
    fn add_2d(
        &self,
        row_start: Option<usize>,
        row_end: Option<usize>,
        col_start: Option<usize>,
        col_end: Option<usize>,
        value: &PySymbol,
    ) -> PyResult<PySymbol> {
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
        let new_id =
            with_tracer(|t| t.create_op(OpType::AddAt { indices }, vec![self.id, value.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 数组操作 (非索引相关)
    // ==========================================

    /// 提取对角线或构造对角矩阵
    fn diag(&self, k: i32) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Diag { k }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 下三角矩阵
    fn tril(&self, k: i32) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Tril { k }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 上三角矩阵
    fn triu(&self, k: i32) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Triu { k }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 挤压维度
    fn squeeze(&self, axis: Option<usize>) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Squeeze { axis }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 扩展维度
    fn unsqueeze(&self, axis: usize) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Unsqueeze { axis }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    /// 重复数组
    fn tile(&self, reps: Vec<usize>) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Tile { reps }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 聚合操作
    // ==========================================

    fn sum(&self, axis: Option<i32>) -> PyResult<PySymbol> {
        let axis_opt = match axis {
            None => None,
            Some(0) => Some(Axis::Row),
            Some(1) => Some(Axis::Col),
            _ => return Err(PyValueError::new_err("axis must be None, 0, or 1")),
        };

        let new_id = with_tracer(|t| t.create_op(OpType::Sum { axis: axis_opt }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn prod(&self, axis: Option<i32>) -> PyResult<PySymbol> {
        let axis_opt = match axis {
            None => None,
            Some(0) => Some(Axis::Row),
            Some(1) => Some(Axis::Col),
            _ => return Err(PyValueError::new_err("axis must be None, 0, or 1")),
        };

        let new_id = with_tracer(|t| t.create_op(OpType::Prod { axis: axis_opt }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn mean(&self, axis: Option<i32>) -> PyResult<PySymbol> {
        let axis_opt = match axis {
            None => None,
            Some(0) => Some(Axis::Row),
            Some(1) => Some(Axis::Col),
            _ => return Err(PyValueError::new_err("axis must be None, 0, or 1")),
        };

        let new_id = with_tracer(|t| t.create_op(OpType::Mean { axis: axis_opt }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn reduce_max(&self, axis: Option<i32>) -> PyResult<PySymbol> {
        let axis_opt = match axis {
            None => None,
            Some(0) => Some(Axis::Row),
            Some(1) => Some(Axis::Col),
            _ => return Err(PyValueError::new_err("axis must be None, 0, or 1")),
        };

        let new_id =
            with_tracer(|t| t.create_op(OpType::ReduceMax { axis: axis_opt }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn reduce_min(&self, axis: Option<i32>) -> PyResult<PySymbol> {
        let axis_opt = match axis {
            None => None,
            Some(0) => Some(Axis::Row),
            Some(1) => Some(Axis::Col),
            _ => return Err(PyValueError::new_err("axis must be None, 0, or 1")),
        };

        let new_id =
            with_tracer(|t| t.create_op(OpType::ReduceMin { axis: axis_opt }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn argmax(&self, axis: Option<i32>) -> PyResult<PySymbol> {
        let axis_opt = match axis {
            None => None,
            Some(0) => Some(Axis::Row),
            Some(1) => Some(Axis::Col),
            _ => return Err(PyValueError::new_err("axis must be None, 0, or 1")),
        };

        let new_id =
            with_tracer(|t| t.create_op(OpType::ArgMax { axis: axis_opt }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn argmin(&self, axis: Option<i32>) -> PyResult<PySymbol> {
        let axis_opt = match axis {
            None => None,
            Some(0) => Some(Axis::Row),
            Some(1) => Some(Axis::Col),
            _ => return Err(PyValueError::new_err("axis must be None, 0, or 1")),
        };

        let new_id =
            with_tracer(|t| t.create_op(OpType::ArgMin { axis: axis_opt }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 比较操作
    // ==========================================

    fn __richcmp__(&self, other: &PySymbol, op: CompareOp) -> PyResult<PySymbol> {
        let op_type = match op {
            CompareOp::Eq => OpType::Eq,
            CompareOp::Ne => OpType::Neq,
            CompareOp::Lt => OpType::Lt,
            CompareOp::Le => OpType::Le,
            CompareOp::Gt => OpType::Gt,
            CompareOp::Ge => OpType::Ge,
        };

        let new_id = with_tracer(|t| t.create_op(op_type, vec![self.id, other.id]))?;

        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 逻辑操作
    // ==========================================

    fn __and__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::And, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn __or__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Or, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn __invert__(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Not, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // Min/Max/Clip
    // ==========================================

    fn max(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Max, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn min(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Min, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn clip(&self, lower: &PySymbol, upper: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Clip, vec![self.id, lower.id, upper.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 多项式和特殊函数
    // ==========================================

    fn polyval(&self, coeffs: Vec<f64>) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::PolyVal { coeffs }, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    fn atan2(&self, other: &PySymbol) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::Atan2, vec![self.id, other.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 插值操作
    // ==========================================

    /// 1D 线性插值
    /// xp: 已知数据点的 x 坐标
    /// fp: 已知数据点的 y 值
    /// extrapolate: 是否允许外推
    fn interp1d(
        &self,
        xp: Vec<f64>,
        fp: Vec<f64>,
        method: Option<String>,
        extrapolate: Option<bool>,
    ) -> PyResult<PySymbol> {
        let interp_method = match method.as_deref() {
            Some("linear") | None => InterpMethod::Linear,
            Some("nearest") => InterpMethod::Nearest,
            Some("zero") => InterpMethod::ZeroOrder,
            _ => {
                return Err(PyValueError::new_err(
                    "method must be 'linear', 'nearest', or 'zero'",
                ));
            }
        };

        let new_id = with_tracer(|t| {
            t.create_op(
                OpType::Interp1D {
                    method: interp_method,
                    xp,
                    fp,
                    extrapolate: extrapolate.unwrap_or(false),
                },
                vec![self.id],
            )
        })?;
        Ok(PySymbol { id: new_id })
    }

    /// N维网格插值
    fn interp_nd(
        &self,
        grid_points: Vec<Vec<f64>>,
        values: Vec<f64>,
        values_shape: Vec<usize>,
        method: Option<String>,
        extrapolate: Option<bool>,
    ) -> PyResult<PySymbol> {
        let interp_method = match method.as_deref() {
            Some("linear") | None => InterpMethod::Linear,
            Some("nearest") => InterpMethod::Nearest,
            Some("zero") => InterpMethod::ZeroOrder,
            _ => {
                return Err(PyValueError::new_err(
                    "method must be 'linear', 'nearest', or 'zero'",
                ));
            }
        };

        let new_id = with_tracer(|t| {
            t.create_op(
                OpType::InterpND {
                    method: interp_method,
                    grid_points,
                    values,
                    values_shape,
                    extrapolate: extrapolate.unwrap_or(false),
                },
                vec![self.id],
            )
        })?;
        Ok(PySymbol { id: new_id })
    }

    /// 1D 查找表 (等距网格优化)
    fn lookup_table_1d(&self, x_min: f64, x_max: f64, values: Vec<f64>) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| {
            t.create_op(
                OpType::LookupTable1D {
                    x_min,
                    x_max,
                    values,
                },
                vec![self.id],
            )
        })?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 条件选择
    // ==========================================

    #[staticmethod]
    fn if_else(
        condition: &PySymbol,
        true_val: &PySymbol,
        false_val: &PySymbol,
    ) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| {
            t.create_op(
                OpType::IfElse,
                vec![condition.id, true_val.id, false_val.id],
            )
        })?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 梯度控制
    // ==========================================

    /// 停止梯度传播
    /// 前向传播时为 Identity，反向传播时梯度为 0
    fn stop_gradient(&self) -> PyResult<PySymbol> {
        let new_id = with_tracer(|t| t.create_op(OpType::StopGradient, vec![self.id]))?;
        Ok(PySymbol { id: new_id })
    }

    // ==========================================
    // 构造函数 (静态方法)
    // ==========================================

    #[staticmethod]
    fn zeros(shape: Vec<usize>) -> PyResult<PySymbol> {
        let dim = match shape.as_slice() {
            [n] => crate::core::types::Dimension::Vector(*n),
            [r, c] => crate::core::types::Dimension::Matrix(*r, *c),
            _ => return Err(PyValueError::new_err("Shape must be 1D or 2D")),
        };

        let new_id = with_tracer(|t| t.create_source(OpType::Zeros, dim))?;
        Ok(PySymbol { id: new_id })
    }

    #[staticmethod]
    fn ones(shape: Vec<usize>) -> PyResult<PySymbol> {
        let dim = match shape.as_slice() {
            [n] => crate::core::types::Dimension::Vector(*n),
            [r, c] => crate::core::types::Dimension::Matrix(*r, *c),
            _ => return Err(PyValueError::new_err("Shape must be 1D or 2D")),
        };

        let new_id = with_tracer(|t| t.create_source(OpType::Ones, dim))?;
        Ok(PySymbol { id: new_id })
    }

    #[staticmethod]
    fn eye(n: usize) -> PyResult<PySymbol> {
        let dim = crate::core::types::Dimension::Matrix(n, n);
        let new_id = with_tracer(|t| t.create_source(OpType::Eye, dim))?;
        Ok(PySymbol { id: new_id })
    }
}
