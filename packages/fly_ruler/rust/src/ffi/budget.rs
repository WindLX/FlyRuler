//! 声明预算的线程局部上下文，与构建器的可变借用分离。

use crate::ir::{ExprNode, budget::ExpressionSize};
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
            ("created_nodes".into(), self.total),
            ("largest_expression_nodes".into(), self.largest),
            ("expression_depth".into(), self.depth),
        ])
    }
    fn check(&mut self, operation: &str, metric: &str, value: usize, limit: usize) -> PyResult<()> {
        if self.failed {
            return Err(BuildBudgetError::new_err(format!(
                "declaration_budget_exceeded: stage=declaration path={} operation={operation} state=failed; discard this builder and start a new System.build()",
                self.path
            )));
        }
        if value > limit {
            self.failed = true;
            return Err(BuildBudgetError::new_err(format!(
                "declaration_budget_exceeded: stage=declaration path={} operation={operation} metric={metric} actual={value} limit={limit}; reduce the declared graph or explicitly raise BuildOptions budgets",
                self.path
            )));
        }
        Ok(())
    }

    /// 构造前预留本次新节点；句柄克隆和共享引用不重新累计子图。
    fn allocate(&mut self, operation: &str, nodes: usize, depth: usize) -> PyResult<()> {
        self.check_depth(operation, depth)?;
        let total = self.total.saturating_add(nodes);
        self.check(operation, "total_nodes", total, self.limits[2])?;
        self.total = total;
        Ok(())
    }

    fn check_depth(&mut self, operation: &str, depth: usize) -> PyResult<()> {
        self.check(operation, "expression_depth", depth, self.limits[1])?;
        self.depth = self.depth.max(depth);
        Ok(())
    }

    /// 封口时核对含合成块的 IR 保留量，避免装配新增节点绕过总量上限。
    pub fn check_retained(&mut self, nodes: usize) -> PyResult<()> {
        self.check("finalize", "stored_expression_nodes", nodes, self.limits[2])
    }

    /// 仅在表达式登记为根时检查可达节点，避免每次运算重扫旧子图。
    fn check_expression(&mut self, operation: &str, node: &ExprNode) -> PyResult<()> {
        let size = ExpressionSize::from_node(node);
        self.check_depth(operation, size.depth)?;
        self.check(operation, "expression_nodes", size.nodes, self.limits[0])?;
        self.largest = self.largest.max(size.nodes);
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
pub(crate) fn allocate(operation: &str, nodes: usize, depth: usize) -> PyResult<()> {
    ACTIVE.with(|cell| match cell.borrow_mut().as_mut() {
        Some(budget) => budget.allocate(operation, nodes, depth),
        None => Budget::default().allocate(operation, nodes, depth),
    })
}

pub(crate) fn check_depth(operation: &str, depth: usize) -> PyResult<()> {
    ACTIVE.with(|cell| match cell.borrow_mut().as_mut() {
        Some(budget) => budget.check_depth(operation, depth),
        None => Budget::default().check_depth(operation, depth),
    })
}

pub(crate) fn check_expression(operation: &str, node: &ExprNode) -> PyResult<()> {
    ACTIVE.with(|cell| match cell.borrow_mut().as_mut() {
        Some(budget) => budget.check_expression(operation, node),
        None => Budget::default().check_expression(operation, node),
    })
}

pub(crate) fn depth_limit() -> usize {
    ACTIVE.with(|cell| {
        cell.borrow()
            .as_ref()
            .map_or(512, |budget| budget.limits[1])
    })
}
