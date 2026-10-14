#[cfg(test)]
mod tests {
    use crate::compiler::check::expr_helpers::infer_expr_dim;
    use crate::ir::ExprNode;
    use crate::ir::kind::SignalKind;
    use crate::model::{DType, Dimension};
    use std::collections::HashMap;

    // ---- helpers ----

    fn lit_shape(shape: Dimension) -> ExprNode {
        ExprNode::Literal {
            dtype: DType::Float,
            shape,
            value: serde_json::json!([]),
        }
    }

    fn shape_literal(shape: &[usize]) -> ExprNode {
        ExprNode::Literal {
            dtype: DType::Float,
            shape: Dimension::Vector(shape.len()),
            value: serde_json::json!(shape),
        }
    }

    fn expr_op(op: &str, args: Vec<ExprNode>) -> ExprNode {
        ExprNode::Expr {
            call: None,
            op: op.to_string(),
            args,
            kwargs: HashMap::new(),
            shape: None,
            dtype: None,
            expr_id: None,
        }
    }

    fn signal(dim: Dimension, kind: SignalKind) -> ExprNode {
        ExprNode::Signal {
            name: "x".to_string(),
            path: "Root.b::x".to_string(),
            signal_kind: kind,
            dim,
            dtype: DType::Float,
            unit: String::new(),
            description: String::new(),
            expr: None,
            expr_id: None,
        }
    }

    fn list_node(items: Vec<ExprNode>) -> ExprNode {
        ExprNode::List { items }
    }

    // ---- element-wise ops ----

    #[test]
    fn test_scalar_times_vector_is_vector() {
        // Scalar() * Vector(3) → Vector(3)
        let node = expr_op(
            "mul",
            vec![
                lit_shape(Dimension::Scalar()),
                lit_shape(Dimension::Vector(3)),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(3)));
    }

    #[test]
    fn test_vector_times_scalar_is_vector() {
        let node = expr_op(
            "mul",
            vec![
                lit_shape(Dimension::Vector(3)),
                lit_shape(Dimension::Scalar()),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(3)));
    }

    #[test]
    fn test_scalar_plus_matrix_is_matrix() {
        let node = expr_op(
            "add",
            vec![
                lit_shape(Dimension::Scalar()),
                lit_shape(Dimension::Matrix(2, 3)),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Matrix(2, 3)));
    }

    #[test]
    fn test_vector_div_scalar_is_vector() {
        let node = expr_op(
            "truediv",
            vec![
                lit_shape(Dimension::Vector(5)),
                lit_shape(Dimension::Scalar()),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(5)));
    }

    #[test]
    fn test_unary_neg_keeps_shape() {
        let node = expr_op("neg", vec![lit_shape(Dimension::Matrix(3, 4))]);
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Matrix(3, 4)));
    }

    #[test]
    fn test_sin_keeps_shape() {
        let node = expr_op("sin", vec![lit_shape(Dimension::Vector(3))]);
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(3)));
    }

    // ---- linear algebra ----

    #[test]
    fn test_matmul_matrix_matrix() {
        let node = expr_op(
            "matmul",
            vec![
                lit_shape(Dimension::Matrix(2, 3)),
                lit_shape(Dimension::Matrix(3, 4)),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Matrix(2, 4)));
    }

    #[test]
    fn test_matmul_matrix_vector() {
        let node = expr_op(
            "matmul",
            vec![
                lit_shape(Dimension::Matrix(3, 2)),
                lit_shape(Dimension::Vector(2)),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(3)));
    }

    #[test]
    fn test_matmul_vector_matrix() {
        let node = expr_op(
            "matmul",
            vec![
                lit_shape(Dimension::Vector(3)),
                lit_shape(Dimension::Matrix(3, 2)),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(2)));
    }

    #[test]
    fn test_matmul_vector_vector_is_scalar() {
        let node = expr_op(
            "matmul",
            vec![
                lit_shape(Dimension::Vector(3)),
                lit_shape(Dimension::Vector(3)),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Scalar()));
    }

    #[test]
    fn test_matmul_matrix_one_column_accepts_scalar_storage() {
        let node = expr_op(
            "matmul",
            vec![
                lit_shape(Dimension::Matrix(3, 1)),
                lit_shape(Dimension::Scalar()),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(3)));
    }

    #[test]
    fn test_matmul_one_by_one_and_scalar_is_scalar() {
        let node = expr_op(
            "matmul",
            vec![
                lit_shape(Dimension::Matrix(1, 1)),
                lit_shape(Dimension::Scalar()),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Scalar()));
    }

    #[test]
    fn test_dot_is_scalar() {
        let node = expr_op(
            "dot",
            vec![
                lit_shape(Dimension::Vector(3)),
                lit_shape(Dimension::Vector(3)),
            ],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Scalar()));
    }

    #[test]
    fn test_norm_is_scalar() {
        let node = expr_op("norm", vec![lit_shape(Dimension::Vector(4))]);
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Scalar()));
    }

    #[test]
    fn test_sum_is_scalar() {
        let node = expr_op("sum", vec![lit_shape(Dimension::Matrix(2, 3))]);
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Scalar()));
    }

    // ---- shape ops ----

    #[test]
    fn test_flatten_matrix_to_vector() {
        let node = expr_op("flatten", vec![lit_shape(Dimension::Matrix(2, 3))]);
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(6)));
    }

    #[test]
    fn test_transpose_matrix() {
        let node = expr_op("transpose", vec![lit_shape(Dimension::Matrix(2, 3))]);
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Matrix(3, 2)));
    }

    #[test]
    fn test_transpose_vector_is_identity() {
        let node = expr_op("transpose", vec![lit_shape(Dimension::Vector(4))]);
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(4)));
    }

    #[test]
    fn test_reshape_uses_declared_target_shape() {
        let node = expr_op(
            "reshape",
            vec![lit_shape(Dimension::Vector(6)), shape_literal(&[2, 3])],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Matrix(2, 3)));
    }

    #[test]
    fn test_concatenate_sums_elements() {
        // concat([Vector(3), Vector(2)]) → Vector(5)
        let node = expr_op(
            "concatenate",
            vec![list_node(vec![
                lit_shape(Dimension::Vector(3)),
                lit_shape(Dimension::Vector(2)),
            ])],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(5)));
    }

    #[test]
    fn test_concatenate_treats_scalars_as_single_storage_elements() {
        let node = expr_op(
            "concatenate",
            vec![list_node(vec![
                lit_shape(Dimension::Scalar()),
                lit_shape(Dimension::Vector(2)),
                lit_shape(Dimension::Scalar()),
            ])],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(4)));
    }

    #[test]
    fn test_stack_creates_matrix() {
        // stack([Vector(3), Vector(3)]) → Matrix(2, 3)
        let node = expr_op(
            "stack",
            vec![list_node(vec![
                lit_shape(Dimension::Vector(3)),
                lit_shape(Dimension::Vector(3)),
            ])],
        );
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Matrix(2, 3)));
    }

    // ---- edge cases ----

    #[test]
    fn test_unknown_op_returns_none() {
        let node = expr_op(
            "unregistered_operation",
            vec![lit_shape(Dimension::Vector(3))],
        );
        assert_eq!(infer_expr_dim(&node), None);
    }

    #[test]
    fn test_signal_physical_uses_signal_dim() {
        let node = signal(Dimension::Vector(5), SignalKind::State);
        assert_eq!(infer_expr_dim(&node), Some(Dimension::Vector(5)));
    }
}
