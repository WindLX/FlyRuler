//! Thread-local declaration budget, separate from the mutably borrowed IR builder.
use crate::ir::budget::ExpressionSize;
use pyo3::prelude::*;
use std::cell::RefCell;
use std::collections::HashMap;

pyo3::create_exception!(_core, BuildBudgetError, pyo3::exceptions::PyValueError);

#[derive(Clone)]
pub(crate) struct Budget {
    limits: [usize; 3],
    pub path: String,
    total: usize,
    largest: usize,
    depth: usize,
    pub failed: bool,
}
impl Default for Budget {
    fn default() -> Self {
        Self {
            limits: [1_000_000, 512, 20_000_000],
            path: "<expression>".into(),
            total: 0,
            largest: 0,
            depth: 0,
            failed: false,
        }
    }
}
impl Budget {
    pub fn new(nodes: usize, depth: usize, total: usize) -> PyResult<Self> {
        if nodes == 0 || depth == 0 || total == 0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "Build limits must be positive integers",
            ));
        }
        Ok(Self {
            limits: [nodes, depth, total],
            ..Self::default()
        })
    }
    pub fn stats(&self) -> HashMap<String, usize> {
        HashMap::from([
            ("expanded_nodes".into(), self.total),
            ("largest_expression_nodes".into(), self.largest),
            ("expression_depth".into(), self.depth),
        ])
    }
    fn reserve(&mut self, operation: &str, size: ExpressionSize) -> PyResult<()> {
        if self.failed {
            return Err(BuildBudgetError::new_err(format!(
                "declaration_budget_exceeded: stage=declaration path={} operation={operation} state=failed; discard this builder and start a new System.build()",
                self.path
            )));
        }
        let predictions = [
            size.nodes,
            size.depth,
            self.total.saturating_add(size.nodes),
        ];
        for ((metric, predicted), limit) in ["expression_nodes", "expression_depth", "total_nodes"]
            .into_iter()
            .zip(predictions)
            .zip(self.limits)
        {
            if predicted > limit {
                self.failed = true;
                return Err(BuildBudgetError::new_err(format!(
                    "declaration_budget_exceeded: stage=declaration path={} operation={operation} metric={metric} predicted={predicted} limit={limit}; use a backend loop or fr.math.call, or explicitly raise BuildLimits",
                    self.path
                )));
            }
        }
        self.total = predictions[2];
        self.largest = self.largest.max(size.nodes);
        self.depth = self.depth.max(size.depth);
        Ok(())
    }
}
thread_local! {
    static ACTIVE: RefCell<Option<Budget>> = const { RefCell::new(None) };
}
pub(crate) fn begin(mut budget: Budget, path: &str) {
    budget.path = path.into();
    ACTIVE.with(|cell| *cell.borrow_mut() = Some(budget));
}
pub(crate) fn path(path: &str) {
    ACTIVE.with(|cell| {
        if let Some(budget) = cell.borrow_mut().as_mut() {
            budget.path = path.into();
        }
    });
}
pub(crate) fn finish() -> Budget {
    ACTIVE.with(|cell| cell.borrow_mut().take().unwrap_or_default())
}
pub(crate) fn reserve(operation: &str, size: ExpressionSize) -> PyResult<ExpressionSize> {
    ACTIVE.with(|cell| match cell.borrow_mut().as_mut() {
        Some(budget) => budget.reserve(operation, size),
        None => Budget::default().reserve(operation, size),
    })?;
    Ok(size)
}

pub(crate) fn depth_limit() -> usize {
    ACTIVE.with(|cell| {
        cell.borrow()
            .as_ref()
            .map_or(512, |budget| budget.limits[1])
    })
}
