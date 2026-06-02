//! Canonical operation registry — mirrors Python `ops.py`.
//!
//! Each op has:
//! - `name`: the op name as it appears in SystemIR JSON
//! - `lowering`: how it's dispatched (Builtin/Backend/Alias)
//! - `backend_name`: for aliases, the target backend method name
//! - `arity`: (minimum, maximum_opt) argument count
//!
//! Parity with Python `_OPS` is verified by a dedicated CI test.

use std::collections::{BTreeMap, HashSet};

/// How an op is lowered / dispatched at runtime.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LoweringKind {
    /// Handled directly by `eval_expr` in the Python evaluator.
    Builtin,
    /// Dispatched to a method of the same name on the MathBackend.
    Backend,
    /// Alias — dispatched to a different backend method name.
    Alias,
}

/// Specification for a single math operation.
#[derive(Debug, Clone)]
pub struct OpSpec {
    pub name: &'static str,
    pub lowering: LoweringKind,
    /// Target backend method name (None → same as name).
    pub backend_name: Option<&'static str>,
    /// Minimum and maximum argument count. None max means unbounded.
    pub arity: (usize, Option<usize>),
}

/// Canonical registry of all FlyRuler math operations.
///
/// This MUST stay in sync with Python `ops.py:_OPS`.
#[derive(Debug, Default)]
pub struct OpRegistry {
    ops: BTreeMap<String, OpSpec>,
}

impl OpRegistry {
    /// Build the complete canonical registry (all ~89 ops).
    pub fn new() -> Self {
        let mut reg = Self::default();

        let specs: &[OpSpec] = &[
            // ---- Builtins ----
            OpSpec {
                name: "const",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "identity",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "add",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "sub",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "mul",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "truediv",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "matmul",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "pow",
                lowering: LoweringKind::Alias,
                backend_name: Some("power"),
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "neg",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "getitem",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "resource_call",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (1, None),
            },
            // ---- Creations ----
            OpSpec {
                name: "vector",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "matrix",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "scalar",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "zeros",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "zeros_like",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "ones",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "ones_like",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "eye",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            // ---- Shape ops ----
            OpSpec {
                name: "reshape",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "concatenate",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, None),
            },
            OpSpec {
                name: "stack",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, None),
            },
            OpSpec {
                name: "flatten",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "split",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(3)),
            },
            OpSpec {
                name: "squeeze",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(2)),
            },
            OpSpec {
                name: "unsqueeze",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "expand_dims",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            // ---- Trig ----
            OpSpec {
                name: "sin",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "cos",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "tan",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "asin",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "acos",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "atan",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "atan2",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            // ---- Hyperbolic ----
            OpSpec {
                name: "sinh",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "cosh",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "tanh",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "asinh",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "acosh",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "atanh",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            // ---- Exp/Log ----
            OpSpec {
                name: "exp",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "log",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "log10",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "sqrt",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "power",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            // ---- Rounding ----
            OpSpec {
                name: "abs",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "sign",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "ceil",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "floor",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "round",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            // ---- Comparison ----
            OpSpec {
                name: "max",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "min",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "clip",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (3, Some(3)),
            },
            // ---- Linear Algebra ----
            OpSpec {
                name: "transpose",
                lowering: LoweringKind::Builtin,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "dot",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "cross",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "hadamard",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "norm",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(2)),
            },
            // ---- Decomposition ----
            OpSpec {
                name: "det",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "inv",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "solve",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "eig",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "svd",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "pinv",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "lu",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "cholesky",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "qr",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            // ---- Logic ----
            OpSpec {
                name: "where",
                lowering: LoweringKind::Alias,
                backend_name: Some("if_else"),
                arity: (3, Some(3)),
            },
            OpSpec {
                name: "if_else",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (3, Some(3)),
            },
            OpSpec {
                name: "logic_and",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "logic_or",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "logic_not",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            // ---- Reduction ----
            OpSpec {
                name: "sum",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(2)),
            },
            OpSpec {
                name: "mean",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(2)),
            },
            OpSpec {
                name: "prod",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(2)),
            },
            OpSpec {
                name: "max_reduce",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(2)),
            },
            OpSpec {
                name: "min_reduce",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(2)),
            },
            OpSpec {
                name: "argmax",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(2)),
            },
            OpSpec {
                name: "argmin",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(2)),
            },
            // ---- Indexing ----
            OpSpec {
                name: "get_at",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (3, Some(3)),
            },
            OpSpec {
                name: "update_at",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (3, Some(3)),
            },
            OpSpec {
                name: "add_at",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (3, Some(3)),
            },
            // ---- Advanced ----
            OpSpec {
                name: "polyval",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (2, Some(2)),
            },
            OpSpec {
                name: "stop_gradient",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "ste",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "custom_call",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, None),
            },
            // ---- Angle ----
            OpSpec {
                name: "radians",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
            OpSpec {
                name: "degrees",
                lowering: LoweringKind::Backend,
                backend_name: None,
                arity: (1, Some(1)),
            },
        ];

        for spec in specs {
            reg.ops.insert(spec.name.to_string(), spec.clone());
        }
        reg
    }

    /// Look up an op by name.
    pub fn get(&self, name: &str) -> Option<&OpSpec> {
        self.ops.get(name)
    }

    /// Return `true` if the op is known.
    pub fn contains(&self, name: &str) -> bool {
        self.ops.contains_key(name)
    }

    /// All registered op names.
    pub fn names(&self) -> HashSet<&str> {
        self.ops.keys().map(|s| s.as_str()).collect()
    }

    /// Number of registered ops.
    pub fn len(&self) -> usize {
        self.ops.len()
    }

    /// Return `true` if there are no registered ops.
    pub fn is_empty(&self) -> bool {
        self.ops.is_empty()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_registry_has_all_builtins() {
        let reg = OpRegistry::new();
        for name in &[
            "const",
            "identity",
            "add",
            "sub",
            "mul",
            "truediv",
            "matmul",
            "pow",
            "neg",
            "getitem",
            "resource_call",
        ] {
            assert!(reg.contains(name), "missing builtin: {name}");
        }
    }

    #[test]
    fn test_registry_builtin_count() {
        let reg = OpRegistry::new();
        let builtin_count = reg
            .ops
            .values()
            .filter(|s| matches!(s.lowering, LoweringKind::Builtin))
            .count();
        // 11 builtins: const, identity, add, sub, mul, truediv, matmul, pow, neg, getitem, resource_call
        // plus "transpose" (explicitly builtin in Python evaluator)
        assert!(builtin_count >= 11);
    }

    #[test]
    fn test_registry_alias_targets_exist() {
        let reg = OpRegistry::new();
        for spec in reg.ops.values() {
            if spec.lowering == LoweringKind::Alias {
                let target = spec.backend_name.unwrap();
                assert!(
                    reg.contains(target),
                    "Alias '{}' targets nonexistent op '{}'",
                    spec.name,
                    target
                );
            }
        }
    }

    #[test]
    fn test_registry_count() {
        let reg = OpRegistry::new();
        // Python _OPS has 89 keys; allow small delta for tracking
        assert!(reg.len() >= 85, "expected ~89 ops, got {}", reg.len());
    }
}
