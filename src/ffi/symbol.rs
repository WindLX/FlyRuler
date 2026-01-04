//! Python bindings for symbolic computation.
//!
//! This module provides Python classes and methods for symbolic execution during block compilation.
//! The `PySymbol` struct wraps the Rust `Symbol` type and provides Python magic methods.

use pyo3::basic::CompareOp;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use std::collections::HashMap;

use crate::ir::symbol::{Symbol, SymbolGroup};
use crate::ir::{Axis, InterpMethod};
use crate::model::SymbolId;
use crate::model::types::Dimension;

/// A symbolic signal wrapper for Python.
///
/// This is a thin Python wrapper around the Rust `Symbol` type.
/// All operations are forwarded to the underlying Symbol.
#[pyclass]
#[derive(Clone)]
pub struct PySymbol {
    /// The underlying Rust Symbol
    inner: Symbol,
}

impl PySymbol {
    /// Creates a new PySymbol from a Rust Symbol.
    pub fn new(symbol: Symbol) -> Self {
        Self { inner: symbol }
    }

    /// Creates a PySymbol from a SymbolId.
    pub fn from_id(id: SymbolId) -> Self {
        Self {
            inner: Symbol::new(id),
        }
    }

    /// Returns a reference to the underlying Symbol.
    pub fn inner(&self) -> &Symbol {
        &self.inner
    }

    /// Consumes self and returns the underlying Symbol.
    pub fn into_inner(self) -> Symbol {
        self.inner
    }

    /// Returns the underlying SymbolId.
    pub fn id(&self) -> SymbolId {
        self.inner.id()
    }
}

#[pymethods]
impl PySymbol {
    // ==========================================
    // 基础算术运算
    // ==========================================

    fn __add__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.add(&other.inner)?))
    }

    fn __sub__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.sub(&other.inner)?))
    }

    fn __mul__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.mul(&other.inner)?))
    }

    fn __truediv__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.div(&other.inner)?))
    }

    fn __pow__(&self, other: &PySymbol, _modulo: Option<&PySymbol>) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.pow(&other.inner)?))
    }

    fn __neg__(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.neg()?))
    }

    fn __matmul__(&self, other: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.matmul(&other.inner)?))
    }

    // ==========================================
    // 三角函数和双曲函数
    // ==========================================

    fn sin(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.sin()?))
    }

    fn cos(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.cos()?))
    }

    fn tan(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.tan()?))
    }

    fn asin(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.asin()?))
    }

    fn acos(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.acos()?))
    }

    fn sinh(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.sinh()?))
    }

    fn cosh(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.cosh()?))
    }

    fn tanh(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.tanh()?))
    }

    // ==========================================
    // 指数和对数
    // ==========================================

    fn exp(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.exp()?))
    }

    fn log(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.log()?))
    }

    // ==========================================
    // 基础数值函数
    // ==========================================

    fn sqrt(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.sqrt()?))
    }

    fn abs(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.abs()?))
    }

    fn sign(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.sign()?))
    }

    fn radians(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.radians()?))
    }

    fn degrees(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.degrees()?))
    }

    fn exp2(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.exp2()?))
    }

    fn expm1(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.expm1()?))
    }

    fn log2(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.log2()?))
    }

    fn log10(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.log10()?))
    }

    fn log1p(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.log1p()?))
    }

    fn floor(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.floor()?))
    }

    fn ceil(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.ceil()?))
    }

    fn round(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.round()?))
    }

    fn erf(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.erf()?))
    }

    fn erfc(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.erfc()?))
    }

    fn sigmoid(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.sigmoid()?))
    }

    fn softplus(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.softplus()?))
    }

    fn relu(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.relu()?))
    }

    fn square(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.square()?))
    }

    fn reciprocal(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.reciprocal()?))
    }

    fn rsqrt(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.rsqrt()?))
    }

    fn asinh(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.asinh()?))
    }

    fn acosh(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.acosh()?))
    }

    fn atanh(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.atanh()?))
    }

    fn atan(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.atan()?))
    }

    // ==========================================
    // 线性代数操作
    // ==========================================

    fn transpose(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.transpose()?))
    }

    fn dot(&self, other: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.dot(&other.inner)?))
    }

    fn cross(&self, other: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.cross(&other.inner)?))
    }

    fn norm(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.norm()?))
    }

    fn hadamard(&self, other: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.hadamard(&other.inner)?))
    }

    fn outer(&self, other: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.outer(&other.inner)?))
    }

    fn inner(&self, other: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.inner(&other.inner)?))
    }

    fn trace(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.trace()?))
    }

    fn det(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.det()?))
    }

    fn inv(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.inv()?))
    }

    fn solve(&self, b: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.solve(&b.inner)?))
    }

    fn cholesky(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.cholesky()?))
    }

    fn qr(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.qr()?))
    }

    fn eig(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.eig()?))
    }

    fn svd(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.svd()?))
    }

    // ==========================================
    // 数组操作
    // ==========================================

    fn reshape(&self, new_shape: Vec<usize>) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.reshape(new_shape)?))
    }

    fn flatten(&self) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.flatten()?))
    }

    fn concatenate(&self, other: &PySymbol, axis: i32) -> PyResult<PySymbol> {
        let axis = match axis {
            0 => Axis::Row,
            1 => Axis::Col,
            _ => return Err(PyValueError::new_err("axis must be 0 or 1")),
        };
        Ok(PySymbol::new(self.inner.concatenate(&other.inner, axis)?))
    }

    fn slice(&self, axis: i32, start: usize, end: usize) -> PyResult<PySymbol> {
        let axis = match axis {
            0 => Axis::Row,
            1 => Axis::Col,
            _ => return Err(PyValueError::new_err("axis must be 0 or 1")),
        };
        Ok(PySymbol::new(self.inner.slice(axis, start, end)?))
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
        Ok(PySymbol::new(self.inner.get_single(index)?))
    }

    /// 切片获取 - 获取指定范围的元素
    fn get_slice(
        &self,
        start: Option<usize>,
        end: Option<usize>,
        step: Option<isize>,
    ) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.get_slice(start, end, step)?))
    }

    /// 花式索引获取 - 使用整数数组获取多个元素
    fn get_indices(&self, indices: Vec<usize>) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.get_indices(indices)?))
    }

    /// 布尔掩码获取 - 使用布尔数组获取元素
    fn get_mask(&self, mask: Vec<bool>) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.get_mask(mask)?))
    }

    /// 2D 索引获取 - 支持行列分别索引
    fn get_2d(
        &self,
        row_start: Option<usize>,
        row_end: Option<usize>,
        col_start: Option<usize>,
        col_end: Option<usize>,
    ) -> PyResult<PySymbol> {
        Ok(PySymbol::new(
            self.inner.get_2d(row_start, row_end, col_start, col_end)?,
        ))
    }

    // ==========================================
    // 索引更新操作 (纯函数式, 返回新数组)
    // ==========================================

    /// 单索引更新 - 返回新数组，在指定位置更新值
    fn update_single(&self, index: usize, value: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(
            self.inner.update_single(index, &value.inner)?,
        ))
    }

    /// 切片更新 - 返回新数组，在指定范围更新值
    fn update_slice(
        &self,
        start: Option<usize>,
        end: Option<usize>,
        step: Option<isize>,
        value: &PySymbol,
    ) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.update_slice(
            start,
            end,
            step,
            &value.inner,
        )?))
    }

    /// 花式索引更新 - 返回新数组，在多个位置更新值
    fn update_indices(&self, indices: Vec<usize>, value: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(
            self.inner.update_indices(indices, &value.inner)?,
        ))
    }

    /// 布尔掩码更新 - 返回新数组，在掩码为 True 的位置更新值
    fn update_mask(&self, mask: Vec<bool>, value: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.update_mask(mask, &value.inner)?))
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
        Ok(PySymbol::new(self.inner.update_2d(
            row_start,
            row_end,
            col_start,
            col_end,
            &value.inner,
        )?))
    }

    // ==========================================
    // 索引累加操作 (纯函数式, 返回新数组)
    // ==========================================

    /// 单索引累加 - 返回新数组，在指定位置累加值
    fn add_single(&self, index: usize, value: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.add_single(index, &value.inner)?))
    }

    /// 切片累加 - 返回新数组，在指定范围累加值
    fn add_slice(
        &self,
        start: Option<usize>,
        end: Option<usize>,
        step: Option<isize>,
        value: &PySymbol,
    ) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.add_slice(
            start,
            end,
            step,
            &value.inner,
        )?))
    }

    /// 花式索引累加 - 返回新数组，在多个位置累加值
    fn add_indices(&self, indices: Vec<usize>, value: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(
            self.inner.add_indices(indices, &value.inner)?,
        ))
    }

    /// 布尔掩码累加 - 返回新数组，在掩码为 True 的位置累加值
    fn add_mask(&self, mask: Vec<bool>, value: &PySymbol) -> PyResult<PySymbol> {
        Ok(PySymbol::new(self.inner.add_mask(mask, &value.inner)?))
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
        Ok(PySymbol::new(self.inner.add_2d(
            row_start,
            row_end,
            col_start,
            col_end,
            &value.inner,
        )?))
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
            [n] => crate::model::types::Dimension::Vector(*n),
            [r, c] => crate::model::types::Dimension::Matrix(*r, *c),
            _ => return Err(PyValueError::new_err("Shape must be 1D or 2D")),
        };

        let new_id = with_tracer(|t| t.create_source(OpType::Zeros, dim))?;
        Ok(PySymbol { id: new_id })
    }

    #[staticmethod]
    fn ones(shape: Vec<usize>) -> PyResult<PySymbol> {
        let dim = match shape.as_slice() {
            [n] => crate::model::types::Dimension::Vector(*n),
            [r, c] => crate::model::types::Dimension::Matrix(*r, *c),
            _ => return Err(PyValueError::new_err("Shape must be 1D or 2D")),
        };

        let new_id = with_tracer(|t| t.create_source(OpType::Ones, dim))?;
        Ok(PySymbol { id: new_id })
    }

    #[staticmethod]
    fn eye(n: usize) -> PyResult<PySymbol> {
        let dim = crate::model::types::Dimension::Matrix(n, n);
        let new_id = with_tracer(|t| t.create_source(OpType::Eye, dim))?;
        Ok(PySymbol { id: new_id })
    }
}

///  PySymbolGroup - 符号组
///
/// 符号组，用于在 compute_* 函数中访问输入/状态/参数。
///
/// 表现为只读字典，支持属性访问和字典索引。
/// 例如：`x.position` 或 `x["position"]`
#[pyclass]
#[derive(Clone, Default)]
pub struct PySymbolGroup {
    /// 信号名称到 PySymbol 的映射
    symbols: HashMap<String, PySymbol>,
}

#[pymethods]
impl PySymbolGroup {
    /// 从字典创建新的符号组
    #[new]
    pub fn new(symbols: &Bound<'_, PyDict>) -> PyResult<Self> {
        let mut map = HashMap::new();
        for (key, value) in symbols.iter() {
            let name: String = key.extract()?;
            let symbol: PySymbol = value.extract()?;
            map.insert(name, symbol);
        }
        Ok(Self { symbols: map })
    }

    #[staticmethod]
    pub fn empty() -> Self {
        Self::default()
    }

    /// 从 HashMap 创建符号组（内部使用）
    #[staticmethod]
    pub fn from_map(symbols: HashMap<String, PySymbol>) -> Self {
        Self { symbols }
    }

    /// 获取信号的键列表
    pub fn keys(&self) -> Vec<String> {
        self.symbols.keys().cloned().collect()
    }

    /// 获取信号的值列表
    pub fn values(&self) -> Vec<PySymbol> {
        self.symbols.values().cloned().collect()
    }

    /// 获取信号数量
    pub fn __len__(&self) -> usize {
        self.symbols.len()
    }

    /// 检查是否包含指定的信号
    pub fn __contains__(&self, key: &str) -> bool {
        self.symbols.contains_key(key)
    }

    /// 通过键访问信号
    pub fn __getitem__(&self, key: &str) -> PyResult<PySymbol> {
        self.symbols
            .get(key)
            .cloned()
            .ok_or(pyo3::exceptions::PyKeyError::new_err(format!(
                "Signal '{}' not found in this group. Available: {:?}",
                key,
                self.symbols.keys().collect::<Vec<_>>()
            )))
    }

    /// 支持属性访问 (x.name)
    fn __getattr__(&self, name: &str) -> PyResult<PySymbol> {
        self.__getitem__(name)
    }

    /// 迭代所有键
    pub fn __iter__(slf: PyRef<'_, Self>) -> PySymbolGroupIter {
        PySymbolGroupIter {
            keys: slf.symbols.keys().cloned().collect(),
            index: 0,
        }
    }

    fn __repr__(&self) -> String {
        format!(
            "<SignalGroup keys={:?}>",
            self.symbols.keys().collect::<Vec<_>>()
        )
    }

    /// 将信号组转换为字典（用于调试）
    pub fn to_dict(&self, py: Python) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (key, symbol) in &self.symbols {
            dict.set_item(key, symbol.clone().into_pyobject(py)?)?;
        }
        Ok(dict.into())
    }

    /// 检查是否为空
    pub fn is_empty(&self) -> bool {
        self.symbols.is_empty()
    }

    /// 获取信号，如果不存在返回 None
    pub fn get(&self, key: &str) -> Option<PySymbol> {
        self.symbols.get(key).cloned()
    }
}

impl PySymbolGroup {
    /// 内部方法：直接从 HashMap 创建（供 compiler 使用）
    pub fn from_hashmap(signals: HashMap<String, PySymbol>) -> Self {
        Self { symbols: signals }
    }

    /// 内部方法：获取内部 HashMap 引用
    pub fn inner(&self) -> &HashMap<String, PySymbol> {
        &self.symbols
    }
}

/// PySymbolGroup 的迭代器
#[pyclass]
pub struct PySymbolGroupIter {
    keys: Vec<String>,
    index: usize,
}

#[pymethods]
impl PySymbolGroupIter {
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }

    fn __next__(mut slf: PyRefMut<'_, Self>) -> Option<String> {
        if slf.index < slf.keys.len() {
            let key = slf.keys[slf.index].clone();
            slf.index += 1;
            Some(key)
        } else {
            None
        }
    }
}
