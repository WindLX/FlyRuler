//! 规范化的表达式元数据推断。
//!
//! 声明期使用本模块立即为每个表达式赋予其存储形状与 dtype。
//! 编译器在校验持久化产物时会再次调用相同函数。让两个阶段共用
//! 同一实现，可避免模型声明的向量布局与后端实际输出的形状不一致。

use std::collections::HashMap;

use serde_json::Value;

use super::{ExprNode, IndexItem};
use crate::model::{DType, Dimension};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ExprMetadata {
    pub dim: Dimension,
    pub dtype: DType,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MetadataError {
    pub operation: String,
    pub reason: String,
}

impl MetadataError {
    fn new(operation: &str, reason: impl Into<String>) -> Self {
        Self {
            operation: operation.into(),
            reason: reason.into(),
        }
    }
}

/// 推断并校验共享表达式子图的元数据。
pub fn infer_expr_meta(node: &ExprNode) -> Result<Option<ExprMetadata>, MetadataError> {
    Inference::default().infer_expr_meta(node)
}

/// 声明与编译共用的算子结果元数据推断。
pub fn infer_operation_meta(
    op: &str,
    args: &[ExprNode],
    kwargs: &HashMap<String, ExprNode>,
) -> Result<Option<ExprMetadata>, MetadataError> {
    Inference::default().infer_operation_meta(op, args, kwargs)
}

/// 校验用户算子输入规格，推断调用结果的元数据。
pub fn infer_call_meta(
    call: &super::call::OperatorCall,
    args: &[ExprNode],
) -> Result<ExprMetadata, MetadataError> {
    Inference::default().infer_call_meta(call, args)
}

/// 单次查询的推断上下文，共享节点只校验一次。
///
/// 仍核对外部 IR 的显式元数据与算子推断结果；缓存不跨查询或构建复用。
#[derive(Default)]
struct Inference {
    memo: HashMap<usize, Option<ExprMetadata>>,
}

impl Inference {
    fn infer_expr_meta(&mut self, node: &ExprNode) -> Result<Option<ExprMetadata>, MetadataError> {
        let key = node as *const ExprNode as usize;
        if let Some(meta) = self.memo.get(&key) {
            return Ok(*meta);
        }
        let meta = self.infer_expr_meta_uncached(node)?;
        self.memo.insert(key, meta);
        Ok(meta)
    }

    fn infer_expr_meta_uncached(
        &mut self,
        node: &ExprNode,
    ) -> Result<Option<ExprMetadata>, MetadataError> {
        match node {
            ExprNode::Signal {
                dim,
                dtype,
                expr,
                signal_kind,
                ..
            } => {
                if signal_kind.is_physical() {
                    Ok(Some(ExprMetadata {
                        dim: *dim,
                        dtype: *dtype,
                    }))
                } else if let Some(inner) = expr {
                    Ok(self.infer_expr_meta(inner)?.or(Some(ExprMetadata {
                        dim: *dim,
                        dtype: *dtype,
                    })))
                } else {
                    Ok(Some(ExprMetadata {
                        dim: *dim,
                        dtype: *dtype,
                    }))
                }
            }
            ExprNode::Expr {
                op,
                args,
                kwargs,
                call,
                shape,
                dtype,
                ..
            } => {
                let inferred = if op == "call" {
                    let call = call
                        .as_deref()
                        .ok_or_else(|| MetadataError::new(op, "missing operator definition"))?;
                    if !kwargs.is_empty() {
                        return Err(MetadataError::new(op, "call attributes must be static"));
                    }
                    Some(self.infer_call_meta(call, args)?)
                } else {
                    if call.is_some() {
                        return Err(MetadataError::new(
                            op,
                            "operator definition on a non-call expression",
                        ));
                    }
                    self.infer_operation_meta(op, args, kwargs)?
                };
                match (shape, dtype, inferred) {
                    (Some(dim), Some(dtype), Some(expected))
                        if *dim != expected.dim || *dtype != expected.dtype =>
                    {
                        Err(MetadataError::new(
                            op,
                            format!(
                                "explicit metadata {:?}/{:?} conflicts with inferred {:?}/{:?}",
                                dim, dtype, expected.dim, expected.dtype
                            ),
                        ))
                    }
                    (Some(dim), Some(dtype), _) => Ok(Some(ExprMetadata {
                        dim: *dim,
                        dtype: *dtype,
                    })),
                    (shape, dtype, Some(expected)) => Ok(Some(ExprMetadata {
                        dim: shape.unwrap_or(expected.dim),
                        dtype: dtype.unwrap_or(expected.dtype),
                    })),
                    _ => Ok(None),
                }
            }
            ExprNode::Literal { shape, dtype, .. } => Ok(Some(ExprMetadata {
                dim: *shape,
                dtype: *dtype,
            })),
            ExprNode::List { items } => self.infer_list_meta(items).map(Some),
            ExprNode::Resource { output_dim, .. } => Ok(output_dim.map(|dim| ExprMetadata {
                dim,
                dtype: DType::Float,
            })),
            ExprNode::Index { .. } => Ok(None),
        }
    }

    fn infer_operation_meta(
        &mut self,
        op: &str,
        args: &[ExprNode],
        kwargs: &HashMap<String, ExprNode>,
    ) -> Result<Option<ExprMetadata>, MetadataError> {
        match op {
            "const" | "scalar" | "vector" | "matrix" => {
                self.required_meta(op, args.first(), "argument 0").map(Some)
            }
            "add" | "sub" | "mul" | "truediv" | "pow" | "power" | "hadamard" | "max" | "min"
            | "clip" | "atan2" | "smooth_abs" | "smooth_positive" | "smooth_clip"
            | "regularized_divide" | "smooth_sqrt" => self.infer_elementwise(op, args).map(Some),
            "where" | "if_else" => self.infer_elementwise(op, &args[1..]).map(Some),
            "greater_than" | "less_than" | "greater_equal" | "less_equal" | "logic_and"
            | "logic_or" => self.infer_elementwise(op, args).map(|meta| {
                Some(ExprMetadata {
                    dim: meta.dim,
                    dtype: DType::Bool,
                })
            }),
            "logic_not" => self
                .required_meta(op, args.first(), "argument 0")
                .map(|meta| {
                    Some(ExprMetadata {
                        dim: meta.dim,
                        dtype: DType::Bool,
                    })
                }),
            "neg" | "sin" | "cos" | "tan" | "asin" | "acos" | "atan" | "sinh" | "cosh" | "tanh"
            | "asinh" | "acosh" | "atanh" | "exp" | "log" | "log10" | "sqrt" | "abs" | "sign"
            | "ceil" | "floor" | "round" | "stop_gradient" | "ste" | "radians" | "degrees"
            | "zeros_like" | "ones_like" => {
                self.required_meta(op, args.first(), "argument 0").map(Some)
            }
            "zeros" | "ones" => literal_shape(op, args.first()).map(|dim| {
                Some(ExprMetadata {
                    dim,
                    dtype: DType::Float,
                })
            }),
            // 零参内建 "time"：返回当前积分阶段（RK stage）的绝对时间标量。
            "time" => Ok(Some(ExprMetadata {
                dim: Dimension::Scalar(),
                dtype: DType::Float,
            })),
            "eye" => literal_integer(op, args.first(), "matrix size").map(|size| {
                Some(ExprMetadata {
                    dim: Dimension::Matrix(size, size),
                    dtype: DType::Float,
                })
            }),
            "reshape" => {
                let source = self.required_meta(op, args.first(), "argument 0")?;
                let dim = literal_shape(op, args.get(1))?;
                if source.dim.num_elements() != dim.num_elements() {
                    return Err(MetadataError::new(
                        op,
                        format!(
                            "cannot reshape {:?} ({} elements) to {:?} ({} elements)",
                            source.dim,
                            source.dim.num_elements(),
                            dim,
                            dim.num_elements()
                        ),
                    ));
                }
                Ok(Some(ExprMetadata {
                    dim,
                    dtype: source.dtype,
                }))
            }
            "flatten" => self
                .required_meta(op, args.first(), "argument 0")
                .map(|meta| {
                    Some(ExprMetadata {
                        dim: Dimension::Vector(meta.dim.num_elements()),
                        dtype: meta.dtype,
                    })
                }),
            "transpose" => self
                .required_meta(op, args.first(), "argument 0")
                .map(|meta| {
                    Some(ExprMetadata {
                        dim: match meta.dim {
                            Dimension::Matrix(rows, cols) => Dimension::Matrix(cols, rows),
                            other => other,
                        },
                        dtype: meta.dtype,
                    })
                }),
            "matmul" => self.infer_matmul(op, args).map(Some),
            "sparse_matvec" => {
                let values = self.required_meta(op, args.first(), "values")?;
                let x = self.required_meta(op, args.get(1), "x")?;
                let nnz = literal_integer(op, kwargs.get("nnz"), "nnz")?;
                let columns = literal_integer(op, kwargs.get("n_cols"), "n_cols")?;
                let rows = literal_integer(op, kwargs.get("n_rows"), "n_rows")?;
                if !matches!(
                    kwargs.get("resource"),
                    Some(ExprNode::Resource {
                        resource_kind: super::kind::ResourceKind::SparsePattern,
                        ..
                    })
                ) {
                    return Err(MetadataError::new(op, "requires a sparse_pattern resource"));
                }
                let vector_matches = |dim: Dimension, n: usize| {
                    matches!(dim, Dimension::Vector(k) if k == n)
                        || (n == 1 && dim == Dimension::Scalar())
                };
                if !vector_matches(values.dim, nnz) || !vector_matches(x.dim, columns) {
                    return Err(MetadataError::new(
                        op,
                        format!(
                            "requires values[{nnz}] and x[{columns}], got {:?} and {:?}",
                            values.dim, x.dim
                        ),
                    ));
                }
                Ok(Some(ExprMetadata {
                    dim: Dimension::Vector(rows),
                    dtype: DType::Float,
                }))
            }
            "solve" => self.infer_solve(op, args).map(Some),
            "dot" | "norm" | "smooth_norm" | "det" => Ok(Some(ExprMetadata {
                dim: Dimension::Scalar(),
                dtype: DType::Float,
            })),
            "cross" => self.infer_elementwise(op, args).map(Some),
            "inv" => self
                .required_meta(op, args.first(), "argument 0")
                .and_then(|meta| match meta.dim {
                    Dimension::Matrix(rows, cols) if rows == cols => Ok(Some(meta)),
                    dim => Err(MetadataError::new(
                        op,
                        format!("requires a square matrix, got {dim:?}"),
                    )),
                }),
            "sum" | "mean" | "prod" | "max_reduce" | "min_reduce" | "argmax" | "argmin" => {
                self.infer_reduction(op, args, kwargs).map(Some)
            }
            "concatenate" => self.infer_concatenate(op, args, kwargs).map(Some),
            "stack" => self.infer_stack(op, args, kwargs).map(Some),
            "getitem" => self.infer_getitem(op, args).map(Some),
            "get_at" => {
                let source = self.required_meta(op, args.first(), "argument 0")?;
                let indices = self.required_meta(op, args.get(1), "indices")?;
                Ok(Some(ExprMetadata {
                    dim: indices.dim,
                    dtype: source.dtype,
                }))
            }
            "update_at" | "add_at" => self.required_meta(op, args.first(), "argument 0").map(Some),
            "polyval" => self
                .required_meta(op, args.get(1), "evaluation points")
                .map(Some),
            "resource_call" => self
                .required_meta(op, kwargs.get("resource"), "resource output")
                .map(Some),
            "squeeze" => {
                let source = self.required_meta(op, args.first(), "argument 0")?;
                let axis = literal_optional_axis(op, kwargs.get("axis"))?;
                let dim = match (source.dim, axis) {
                    (Dimension::Scalar(), None) => Dimension::Scalar(),
                    (Dimension::Vector(1), None | Some(0 | -1)) => Dimension::Scalar(),
                    (Dimension::Vector(_), None) => source.dim,
                    (Dimension::Matrix(1, 1), None) => Dimension::Scalar(),
                    (Dimension::Matrix(1, cols), None | Some(0 | -2)) => Dimension::Vector(cols),
                    (Dimension::Matrix(rows, 1), None | Some(1 | -1)) => Dimension::Vector(rows),
                    (dim, axis) => {
                        return Err(MetadataError::new(
                            op,
                            format!("cannot squeeze axis {axis:?} of {dim:?}"),
                        ));
                    }
                };
                Ok(Some(ExprMetadata {
                    dim,
                    dtype: source.dtype,
                }))
            }
            "unsqueeze" | "expand_dims" => {
                let source = self.required_meta(op, args.first(), "argument 0")?;
                let axis = literal_optional_axis(op, kwargs.get("axis"))?
                    .ok_or_else(|| MetadataError::new(op, "axis is required"))?;
                let dim = match (source.dim, axis) {
                    (Dimension::Scalar(), 0 | -1) => Dimension::Vector(1),
                    (Dimension::Vector(size), 0 | -2) => Dimension::Matrix(1, size),
                    (Dimension::Vector(size), 1 | -1) => Dimension::Matrix(size, 1),
                    (Dimension::Matrix(_, _), _) => {
                        return Err(MetadataError::new(
                            op,
                            "expanding a matrix would create unsupported rank-3 storage",
                        ));
                    }
                    (dim, axis) => {
                        return Err(MetadataError::new(
                            op,
                            format!("axis {axis} is invalid for {dim:?}"),
                        ));
                    }
                };
                Ok(Some(ExprMetadata {
                    dim,
                    dtype: source.dtype,
                }))
            }
            _ => Err(MetadataError::new(
                op,
                "operation has no metadata inference rule",
            )),
        }
    }

    fn required_meta(
        &mut self,
        op: &str,
        node: Option<&ExprNode>,
        argument: &str,
    ) -> Result<ExprMetadata, MetadataError> {
        self.infer_expr_meta(
            node.ok_or_else(|| MetadataError::new(op, format!("missing {argument}")))?,
        )?
        .ok_or_else(|| MetadataError::new(op, format!("cannot infer metadata for {argument}")))
    }

    fn infer_list_meta(&mut self, items: &[ExprNode]) -> Result<ExprMetadata, MetadataError> {
        let first = self.required_meta("list", items.first(), "item 0")?;
        for (index, item) in items.iter().enumerate().skip(1) {
            let meta = self.required_meta("list", Some(item), &format!("item {index}"))?;
            if meta != first {
                return Err(MetadataError::new(
                    "list",
                    format!("item {index} has {meta:?}, expected {first:?}"),
                ));
            }
        }
        let dim = match first.dim {
            Dimension::Scalar() => Dimension::Vector(items.len()),
            Dimension::Vector(cols) => Dimension::Matrix(items.len(), cols),
            Dimension::Matrix(_, _) => {
                return Err(MetadataError::new(
                    "list",
                    "matrix items would create unsupported rank-3 storage",
                ));
            }
        };
        Ok(ExprMetadata {
            dim,
            dtype: first.dtype,
        })
    }

    fn infer_elementwise(
        &mut self,
        op: &str,
        args: &[ExprNode],
    ) -> Result<ExprMetadata, MetadataError> {
        let mut result = self.required_meta(op, args.first(), "argument 0")?;
        for (index, arg) in args.iter().enumerate().skip(1) {
            let meta = self.required_meta(op, Some(arg), &format!("argument {index}"))?;
            if result.dim == Dimension::Scalar() {
                result.dim = meta.dim;
            } else if meta.dim != Dimension::Scalar() && meta.dim != result.dim {
                return Err(MetadataError::new(
                    op,
                    format!(
                        "only scalar broadcast or identical shapes are supported, got {:?} and {:?}",
                        result.dim, meta.dim
                    ),
                ));
            }
            if meta.dtype == DType::Float {
                result.dtype = DType::Float;
            }
        }
        Ok(result)
    }

    fn infer_matmul(&mut self, op: &str, args: &[ExprNode]) -> Result<ExprMetadata, MetadataError> {
        let lhs = self.required_meta(op, args.first(), "left operand")?;
        let rhs = self.required_meta(op, args.get(1), "right operand")?;
        let dim = match (lhs.dim, rhs.dim) {
            (Dimension::Matrix(rows, inner), Dimension::Matrix(rhs_rows, cols))
                if inner == rhs_rows =>
            {
                Dimension::Matrix(rows, cols)
            }
            (Dimension::Matrix(rows, inner), Dimension::Vector(rhs_rows)) if inner == rhs_rows => {
                Dimension::Vector(rows)
            }
            (Dimension::Vector(inner), Dimension::Matrix(rhs_rows, cols)) if inner == rhs_rows => {
                Dimension::Vector(cols)
            }
            (Dimension::Vector(lhs_size), Dimension::Vector(rhs_size)) if lhs_size == rhs_size => {
                Dimension::Scalar()
            }
            // FlyRuler stores a scalar and a one-element vector identically.  A
            // declared ``(1,)`` signal therefore reaches the IR as Scalar.  Treat
            // it as a length-one vector only at the matmul boundary so common
            // state-space forms such as ``B(m, 1) @ u(1)`` retain their linear
            // algebra meaning without changing scalar broadcasting elsewhere.
            (Dimension::Matrix(rows, 1), Dimension::Scalar()) => {
                if rows == 1 {
                    Dimension::Scalar()
                } else {
                    Dimension::Vector(rows)
                }
            }
            (Dimension::Scalar(), Dimension::Matrix(1, cols)) => {
                if cols == 1 {
                    Dimension::Scalar()
                } else {
                    Dimension::Vector(cols)
                }
            }
            (Dimension::Vector(1), Dimension::Scalar())
            | (Dimension::Scalar(), Dimension::Vector(1))
            | (Dimension::Scalar(), Dimension::Scalar()) => Dimension::Scalar(),
            dims => {
                return Err(MetadataError::new(
                    op,
                    format!("incompatible operands {dims:?}"),
                ));
            }
        };
        Ok(ExprMetadata {
            dim,
            dtype: DType::Float,
        })
    }

    fn infer_solve(&mut self, op: &str, args: &[ExprNode]) -> Result<ExprMetadata, MetadataError> {
        let matrix = self.required_meta(op, args.first(), "coefficient matrix")?;
        let rhs = self.required_meta(op, args.get(1), "right-hand side")?;
        let Dimension::Matrix(rows, cols) = matrix.dim else {
            return Err(MetadataError::new(
                op,
                format!("A must be a matrix, got {:?}", matrix.dim),
            ));
        };
        if rows != cols {
            return Err(MetadataError::new(
                op,
                format!("A must be square, got {rows}x{cols}"),
            ));
        }
        let rhs_rows = match rhs.dim {
            Dimension::Vector(size) => size,
            Dimension::Matrix(size, _) => size,
            Dimension::Scalar() => 1,
        };
        if rhs_rows != rows {
            return Err(MetadataError::new(
                op,
                format!("b.shape[0] must equal {rows}, got {rhs_rows}"),
            ));
        }
        Ok(ExprMetadata {
            dim: rhs.dim,
            dtype: DType::Float,
        })
    }

    fn infer_reduction(
        &mut self,
        op: &str,
        args: &[ExprNode],
        kwargs: &HashMap<String, ExprNode>,
    ) -> Result<ExprMetadata, MetadataError> {
        let source = self.required_meta(op, args.first(), "input")?;
        let axis = literal_optional_axis(op, kwargs.get("axis"))?;
        let dim = match (source.dim, axis) {
            (_, None) | (Dimension::Scalar(), _) | (Dimension::Vector(_), Some(0 | -1)) => {
                Dimension::Scalar()
            }
            (Dimension::Matrix(_, cols), Some(0 | -2)) => Dimension::Vector(cols),
            (Dimension::Matrix(rows, _), Some(1 | -1)) => Dimension::Vector(rows),
            (dim, Some(axis)) => {
                return Err(MetadataError::new(
                    op,
                    format!("axis {axis} is invalid for {dim:?}"),
                ));
            }
        };
        Ok(ExprMetadata {
            dim,
            dtype: if matches!(op, "argmax" | "argmin") {
                DType::Float
            } else {
                source.dtype
            },
        })
    }

    fn infer_concatenate(
        &mut self,
        op: &str,
        args: &[ExprNode],
        kwargs: &HashMap<String, ExprNode>,
    ) -> Result<ExprMetadata, MetadataError> {
        let items = list_items(op, args)?;
        let metadata = items
            .iter()
            .enumerate()
            .map(|(index, item)| self.required_meta(op, Some(item), &format!("item {index}")))
            .collect::<Result<Vec<_>, _>>()?;
        let first = metadata[0];
        let axis = literal_optional_axis(op, kwargs.get("axis"))?.unwrap_or(0);

        // FlyRuler uses concatenate to assemble public flat vectors from scalar
        // measurements and vector groups. NumPy represents a scalar as a 0-D
        // array, but at this modeling boundary a Scalar is one storage element.
        // Treat Scalar/Vector mixtures as one-dimensional only; matrix axes retain
        // strict NumPy rank and non-concatenated-axis compatibility below.
        if matches!(axis, 0 | -1)
            && metadata
                .iter()
                .all(|meta| matches!(meta.dim, Dimension::Scalar() | Dimension::Vector(_)))
        {
            let size = metadata.iter().map(|meta| meta.dim.num_elements()).sum();
            let dtype = if metadata.iter().any(|meta| meta.dtype == DType::Float) {
                DType::Float
            } else {
                first.dtype
            };
            return Ok(ExprMetadata {
                dim: Dimension::Vector(size),
                dtype,
            });
        }

        let mut dim = first.dim;
        let mut dtype = first.dtype;
        for next in metadata.iter().skip(1) {
            dim = match (dim, next.dim, axis) {
                (Dimension::Vector(lhs), Dimension::Vector(rhs), 0 | -1) => {
                    Dimension::Vector(lhs + rhs)
                }
                (
                    Dimension::Matrix(lhs_rows, cols),
                    Dimension::Matrix(rhs_rows, rhs_cols),
                    0 | -2,
                ) if cols == rhs_cols => Dimension::Matrix(lhs_rows + rhs_rows, cols),
                (
                    Dimension::Matrix(rows, lhs_cols),
                    Dimension::Matrix(rhs_rows, rhs_cols),
                    1 | -1,
                ) if rows == rhs_rows => Dimension::Matrix(rows, lhs_cols + rhs_cols),
                dims => {
                    return Err(MetadataError::new(
                        op,
                        format!(
                            "cannot concatenate {dims:?}; ranks and non-concatenated axes must match"
                        ),
                    ));
                }
            };
            if next.dtype == DType::Float {
                dtype = DType::Float;
            }
        }
        Ok(ExprMetadata { dim, dtype })
    }

    fn infer_stack(
        &mut self,
        op: &str,
        args: &[ExprNode],
        kwargs: &HashMap<String, ExprNode>,
    ) -> Result<ExprMetadata, MetadataError> {
        let items = list_items(op, args)?;
        let first = self.required_meta(op, items.first(), "item 0")?;
        for (index, item) in items.iter().enumerate().skip(1) {
            let next = self.required_meta(op, Some(item), &format!("item {index}"))?;
            if next != first {
                return Err(MetadataError::new(
                    op,
                    format!("item {index} has {next:?}, expected {first:?}"),
                ));
            }
        }
        let axis = literal_optional_axis(op, kwargs.get("axis"))?.unwrap_or(0);
        let dim = match (first.dim, axis) {
            (Dimension::Scalar(), 0 | -1) => Dimension::Vector(items.len()),
            (Dimension::Vector(size), 0 | -2) => Dimension::Matrix(items.len(), size),
            (Dimension::Vector(size), 1 | -1) => Dimension::Matrix(size, items.len()),
            (Dimension::Matrix(_, _), _) => {
                return Err(MetadataError::new(
                    op,
                    "stacking matrices would create unsupported rank-3 storage",
                ));
            }
            (dim, axis) => {
                return Err(MetadataError::new(
                    op,
                    format!("axis {axis} is invalid for {dim:?}"),
                ));
            }
        };
        Ok(ExprMetadata {
            dim,
            dtype: first.dtype,
        })
    }

    fn infer_getitem(
        &mut self,
        op: &str,
        args: &[ExprNode],
    ) -> Result<ExprMetadata, MetadataError> {
        let source = self.required_meta(op, args.first(), "indexed value")?;
        let ExprNode::Index { items } = args
            .get(1)
            .ok_or_else(|| MetadataError::new(op, "missing index"))?
        else {
            return Err(MetadataError::new(
                op,
                "normal indexing requires a typed Index node",
            ));
        };
        let dim = match source.dim {
            // FlyRuler canonicalizes a one-element vector to Scalar in the Rust
            // model type. Existing models nevertheless use ``signal[0]`` for both
            // ``dim=1`` and ``dim=(1,)`` declarations. Preserve that established
            // storage convention by treating index 0/-1 as the scalar identity.
            Dimension::Scalar() if items.len() == 1 => match &items[0] {
                IndexItem::Integer { value: 0 | -1 } => Dimension::Scalar(),
                IndexItem::Integer { value } => {
                    return Err(MetadataError::new(
                        op,
                        format!("scalar storage only accepts index 0 or -1, got {value}"),
                    ));
                }
                IndexItem::Slice { .. } => {
                    return Err(MetadataError::new(
                        op,
                        "slicing scalar storage is ambiguous; use the signal directly",
                    ));
                }
            },
            Dimension::Vector(size) if items.len() == 1 => match &items[0] {
                IndexItem::Integer { value } => {
                    checked_integer(op, *value, size)?;
                    Dimension::Scalar()
                }
                item @ IndexItem::Slice { .. } => Dimension::Vector(slice_len(op, size, item)?),
            },
            Dimension::Matrix(rows, cols) if items.len() == 1 => match &items[0] {
                IndexItem::Integer { value } => {
                    checked_integer(op, *value, rows)?;
                    Dimension::Vector(cols)
                }
                item @ IndexItem::Slice { .. } => {
                    Dimension::Matrix(slice_len(op, rows, item)?, cols)
                }
            },
            Dimension::Matrix(rows, cols) if items.len() == 2 => match (&items[0], &items[1]) {
                (IndexItem::Integer { value: row }, IndexItem::Integer { value: col }) => {
                    checked_integer(op, *row, rows)?;
                    checked_integer(op, *col, cols)?;
                    Dimension::Scalar()
                }
                (IndexItem::Integer { value }, col) => {
                    checked_integer(op, *value, rows)?;
                    Dimension::Vector(slice_len(op, cols, col)?)
                }
                (row, IndexItem::Integer { value }) => {
                    checked_integer(op, *value, cols)?;
                    Dimension::Vector(slice_len(op, rows, row)?)
                }
                (row, col) => {
                    Dimension::Matrix(slice_len(op, rows, row)?, slice_len(op, cols, col)?)
                }
            },
            dim => {
                return Err(MetadataError::new(
                    op,
                    format!("invalid {}-axis index for {dim:?}", items.len()),
                ));
            }
        };
        Ok(ExprMetadata {
            dim,
            dtype: source.dtype,
        })
    }

    fn infer_call_meta(
        &mut self,
        call: &super::call::OperatorCall,
        args: &[ExprNode],
    ) -> Result<ExprMetadata, MetadataError> {
        call.validate()
            .map_err(|reason| MetadataError::new("call", reason))?;
        if args.len() != call.definition.inputs.len() {
            return Err(MetadataError::new(
                "call",
                format!(
                    "{} expects {} inputs, got {}",
                    call.definition.id,
                    call.definition.inputs.len(),
                    args.len()
                ),
            ));
        }
        for (index, (arg, spec)) in args.iter().zip(&call.definition.inputs).enumerate() {
            let actual = self
                .infer_expr_meta(arg)?
                .ok_or_else(|| MetadataError::new("call", "input metadata unavailable"))?;
            let dim = spec
                .dimension()
                .map_err(|reason| MetadataError::new("call", reason))?;
            if actual.dim != dim || actual.dtype != spec.dtype {
                return Err(MetadataError::new(
                    "call",
                    format!(
                        "{} input {index}: expected {:?}/{:?}, got {:?}/{:?}",
                        call.definition.id, dim, spec.dtype, actual.dim, actual.dtype
                    ),
                ));
            }
        }
        Ok(ExprMetadata {
            dim: call
                .definition
                .output
                .dimension()
                .map_err(|reason| MetadataError::new("call", reason))?,
            dtype: call.definition.output.dtype,
        })
    }
}

fn list_items<'a>(op: &str, args: &'a [ExprNode]) -> Result<&'a [ExprNode], MetadataError> {
    match args.first() {
        Some(ExprNode::List { items }) if !items.is_empty() => Ok(items),
        _ => Err(MetadataError::new(op, "requires a non-empty list argument")),
    }
}

fn literal_integer(op: &str, node: Option<&ExprNode>, name: &str) -> Result<usize, MetadataError> {
    match node {
        Some(ExprNode::Literal { value, .. }) => {
            value.as_u64().map(|value| value as usize).ok_or_else(|| {
                MetadataError::new(op, format!("{name} must be a non-negative integer literal"))
            })
        }
        _ => Err(MetadataError::new(
            op,
            format!("{name} must be an integer literal"),
        )),
    }
}

fn literal_shape(op: &str, node: Option<&ExprNode>) -> Result<Dimension, MetadataError> {
    let Some(ExprNode::Literal { value, .. }) = node else {
        return Err(MetadataError::new(op, "shape must be a literal"));
    };
    let dimensions = match value {
        Value::Array(items) => items
            .iter()
            .map(|item| item.as_u64().map(|value| value as usize))
            .collect::<Option<Vec<_>>>(),
        Value::Number(number) => number.as_u64().map(|value| vec![value as usize]),
        _ => None,
    }
    .ok_or_else(|| MetadataError::new(op, "shape must contain non-negative integers"))?;
    Dimension::try_from_vec(&dimensions).map_err(|error| MetadataError::new(op, error.to_string()))
}

fn literal_optional_axis(
    op: &str,
    node: Option<&ExprNode>,
) -> Result<Option<isize>, MetadataError> {
    match node {
        None
        | Some(ExprNode::Literal {
            value: Value::Null, ..
        }) => Ok(None),
        Some(ExprNode::Literal { value, .. }) => value
            .as_i64()
            .map(|axis| Some(axis as isize))
            .ok_or_else(|| MetadataError::new(op, "axis must be an integer literal or None")),
        _ => Err(MetadataError::new(
            op,
            "axis must be an integer literal or None",
        )),
    }
}

fn checked_integer(op: &str, index: isize, len: usize) -> Result<(), MetadataError> {
    let len = len as isize;
    if index < -len || index >= len {
        return Err(MetadataError::new(
            op,
            format!("index {index} is out of bounds for axis length {len}"),
        ));
    }
    Ok(())
}

fn slice_len(op: &str, len: usize, item: &IndexItem) -> Result<usize, MetadataError> {
    let IndexItem::Slice { start, stop, step } = item else {
        return Err(MetadataError::new(op, "expected a slice selector"));
    };
    let step = step.unwrap_or(1);
    if step == 0 {
        return Err(MetadataError::new(op, "slice step cannot be zero"));
    }
    let len = len as isize;
    let (mut start, mut stop) = if step > 0 {
        (start.unwrap_or(0), stop.unwrap_or(len))
    } else {
        (start.unwrap_or(len - 1), stop.unwrap_or(-1))
    };
    if start < 0 {
        start += len;
    }
    if stop < 0 && !(step < 0 && stop == -1) {
        stop += len;
    }
    if step > 0 {
        start = start.clamp(0, len);
        stop = stop.clamp(0, len);
        Ok(if stop <= start {
            0
        } else {
            ((stop - start - 1) / step + 1) as usize
        })
    } else {
        start = start.clamp(-1, len - 1);
        stop = stop.clamp(-1, len - 1);
        Ok(if stop >= start {
            0
        } else {
            ((start - stop - 1) / -step + 1) as usize
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sparse_matvec_validates_dynamic_input_shapes() {
        let literal = |n| ExprNode::Literal {
            value: serde_json::json!(n),
            shape: Dimension::Scalar(),
            dtype: DType::Float,
        };
        let mut kwargs = HashMap::from([
            ("nnz".to_string(), literal(5)),
            ("n_cols".to_string(), literal(3)),
            ("n_rows".to_string(), literal(4)),
            (
                "resource".to_string(),
                ExprNode::Resource {
                    path: "Root::pattern".into(),
                    name: "pattern".into(),
                    resource_kind: super::super::kind::ResourceKind::SparsePattern,
                    output_dim: Some(Dimension::Vector(4)),
                },
            ),
        ]);
        let vector = |n| ExprNode::Literal {
            value: serde_json::json!(vec![0.0; n]),
            shape: Dimension::Vector(n),
            dtype: DType::Float,
        };
        let valid = infer_operation_meta("sparse_matvec", &[vector(5), vector(3)], &kwargs)
            .expect("valid sparse product")
            .expect("metadata");
        assert_eq!(valid.dim, Dimension::Vector(4));
        assert!(infer_operation_meta("sparse_matvec", &[vector(4), vector(3)], &kwargs).is_err());
        kwargs.remove("resource");
        assert!(infer_operation_meta("sparse_matvec", &[vector(5), vector(3)], &kwargs).is_err());
    }

    #[test]
    fn time_builtin_infers_float_scalar() {
        let node = ExprNode::Expr {
            call: None,
            op: "time".to_string(),
            args: Vec::new(),
            kwargs: HashMap::new(),
            shape: None,
            dtype: None,
            expr_id: None,
        };
        let meta = infer_expr_meta(&node).expect("infer").expect("some meta");
        assert_eq!(meta.dim, Dimension::Scalar());
        assert_eq!(meta.dtype, DType::Float);
    }
}
