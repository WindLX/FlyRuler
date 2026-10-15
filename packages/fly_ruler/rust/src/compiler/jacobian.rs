//! 延迟系统级 Jacobian 查询的编译。
//!
//! Jacobian 查询刻意不作为普通表达式算子。其目标可能位于声明
//! 系统下方数层 Block 中，且 JAX 必须收到一个能以独立 `wrt`
//! 值重新计算该依赖闭包的可调用对象。因此本模块在拓扑物化
//! 之前先展开一次物理路由与 Block 输出表达式，并记录一个供
//! 后端代码生成消费的类型化程序。

use std::collections::{BTreeSet, HashMap, HashSet};
use std::sync::Arc;

use serde::{Deserialize, Serialize};

use crate::error::{FlyRulerError, FlyRulerResult};
use crate::ir::{ExprNode, JacobianRequestIr, PortDecl, SignalKind, SystemIr};
use crate::model::path::make_port_path;

/// 一个合成 Jacobian Block 的完整解析导数程序。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct JacobianPlan {
    pub request: JacobianRequestIr,
    pub expression: ExprNode,
    /// 按稳定顺序排列的 `(原始物理路径, 查询局部输入名)`。
    pub leaf_inputs: Vec<(String, String)>,
}

struct Expander<'a> {
    memo: HashMap<usize, ExprNode>,
    signals: &'a crate::ir::IrSignalIndex,
    connections: &'a HashMap<String, String>,
    outputs: &'a HashMap<String, &'a ExprNode>,
    scope_path: &'a str,
    wrt_path: &'a str,
    /// 当公开查询使用 System 输出代理时，`wrt_path` 对应的
    /// 物理生产者。依赖表达式引用该生产者，而非下游代理连接。
    wrt_source_path: String,
    leaves: BTreeSet<String>,
    active_outputs: HashSet<String>,
    found_wrt: bool,
}

impl<'a> Expander<'a> {
    fn resolve_connection(&self, path: &str) -> FlyRulerResult<String> {
        let mut current = path.to_string();
        let mut visited = HashSet::new();
        while let Some(source) = self.connections.get(&current) {
            if !visited.insert(current.clone()) {
                return Err(FlyRulerError::InvalidJacobianQuery {
                    query_path: path.into(),
                    reason: format!("connection cycle while resolving '{path}'"),
                });
            }
            current = source.clone();
            // A public subsystem input can itself be connected from its
            // parent.  It is nevertheless the requested differentiation
            // coordinate, so dependency expansion must stop at that boundary
            // instead of routing through to the parent's source.
            if current == self.wrt_path {
                break;
            }
            if self.signals.get(&current).is_some_and(|metadata| {
                metadata.kind == SignalKind::SystemInput
                    && current
                        .split_once("::")
                        .is_some_and(|(owner, _name)| owner == self.scope_path)
            }) {
                break;
            }
        }
        Ok(current)
    }

    fn expand_signal(&mut self, path: &str) -> FlyRulerResult<ExprNode> {
        // A block input chosen as `wrt` is a real cut point even when it has an
        // upstream connection. For output/system proxy signals we compare again
        // after routing so callers can query the producer's public handle.
        if path == self.wrt_path || path == self.wrt_source_path {
            self.found_wrt = true;
            self.leaves.insert(self.wrt_path.into());
            return self.signal_node(self.wrt_path);
        }
        let resolved = self.resolve_connection(path)?;
        if resolved == self.wrt_path || resolved == self.wrt_source_path {
            self.found_wrt = true;
            self.leaves.insert(self.wrt_path.into());
            return self.signal_node(self.wrt_path);
        }
        if let Some(expression) = self.outputs.get(&resolved).map(|node| (*node).clone()) {
            if !self.active_outputs.insert(resolved.clone()) {
                return Err(FlyRulerError::InvalidJacobianQuery {
                    query_path: resolved,
                    reason: "cyclic output expression dependency".into(),
                });
            }
            let expanded = self.expand_node(&expression)?;
            self.active_outputs.remove(&resolved);
            return Ok(expanded);
        }
        self.leaves.insert(resolved.clone());
        self.signal_node(&resolved)
    }

    fn signal_node(&self, path: &str) -> FlyRulerResult<ExprNode> {
        let metadata =
            self.signals
                .get(path)
                .ok_or_else(|| FlyRulerError::InvalidJacobianQuery {
                    query_path: path.into(),
                    reason: format!("unknown physical signal '{path}' while expanding output"),
                })?;
        Ok(ExprNode::Signal {
            name: metadata.name.clone(),
            path: metadata.path.clone(),
            signal_kind: metadata.kind,
            dim: metadata.dim,
            dtype: metadata.dtype,
            unit: metadata.unit.clone(),
            description: metadata.description.clone(),
            expr: None,
            expr_id: None,
        })
    }

    fn expand_node(&mut self, node: &ExprNode) -> FlyRulerResult<ExprNode> {
        let key = node as *const ExprNode as usize;
        if let Some(result) = self.memo.get(&key) {
            return Ok(result.clone());
        }
        let result = match node {
            ExprNode::Signal {
                path, signal_kind, ..
            } if signal_kind.is_physical() => self.expand_signal(path)?,
            ExprNode::Signal {
                name,
                path,
                signal_kind,
                dim,
                dtype,
                unit,
                description,
                expr,
                expr_id,
            } => ExprNode::Signal {
                name: name.clone(),
                path: path.clone(),
                signal_kind: *signal_kind,
                dim: *dim,
                dtype: *dtype,
                unit: unit.clone(),
                description: description.clone(),
                expr: expr
                    .as_deref()
                    .map(|inner| self.expand_node(inner).map(Arc::new))
                    .transpose()?,
                expr_id: expr_id.clone(),
            },
            ExprNode::Expr {
                call,
                op,
                args,
                kwargs,
                shape,
                dtype,
                expr_id,
            } => ExprNode::Expr {
                call: call.clone(),
                op: op.clone(),
                args: args
                    .iter()
                    .map(|arg| self.expand_node(arg))
                    .collect::<FlyRulerResult<Vec<_>>>()?,
                kwargs: kwargs
                    .iter()
                    .map(|(key, value)| Ok((key.clone(), self.expand_node(value)?)))
                    .collect::<FlyRulerResult<HashMap<_, _>>>()?,
                shape: *shape,
                dtype: *dtype,
                expr_id: expr_id.clone(),
            },
            ExprNode::List { items } => ExprNode::List {
                items: items
                    .iter()
                    .map(|item| self.expand_node(item))
                    .collect::<FlyRulerResult<Vec<_>>>()?,
            },
            other => other.clone(),
        };
        self.memo.insert(key, result.clone());
        Ok(result)
    }
}

/// 展开每个查询，并把显式叶输入拓扑加入其合成 Block。
pub(crate) fn prepare_jacobian_queries(ir: &mut SystemIr) -> FlyRulerResult<Vec<JacobianPlan>> {
    let signals = ir.signal_index();
    let connections = ir
        .all_connections()
        .into_iter()
        .map(|connection| (connection.dst.clone(), connection.src.clone()))
        .collect::<HashMap<_, _>>();
    let mut outputs = HashMap::new();
    let mut requests = Vec::new();
    collect_query_sources(ir, &mut outputs, &mut requests);
    let mut plans = Vec::with_capacity(requests.len());

    for request in requests {
        let mut wrt_source_path = request.wrt_path.clone();
        if signals
            .get(&request.wrt_path)
            .is_some_and(|metadata| metadata.kind == SignalKind::SystemOutput)
        {
            let mut visited = HashSet::new();
            while let Some(source) = connections.get(&wrt_source_path) {
                if !visited.insert(wrt_source_path.clone()) {
                    return Err(FlyRulerError::InvalidJacobianQuery {
                        query_path: request.block_path.clone(),
                        reason: format!(
                            "connection cycle while resolving wrt output '{}'",
                            request.wrt_path
                        ),
                    });
                }
                wrt_source_path = source.clone();
            }
        }
        let mut expander = Expander {
            memo: HashMap::new(),
            signals: &signals,
            connections: &connections,
            outputs: &outputs,
            scope_path: &request.scope_path,
            wrt_path: &request.wrt_path,
            wrt_source_path,
            leaves: BTreeSet::new(),
            active_outputs: HashSet::new(),
            found_wrt: false,
        };
        let expression = expander.expand_signal(&request.output_path)?;
        if !expander.found_wrt {
            return Err(FlyRulerError::JacobianNoDependency {
                query_path: request.block_path.clone(),
                output_path: request.output_path.clone(),
                wrt_path: request.wrt_path.clone(),
            });
        }

        let mut leaf_inputs = Vec::new();
        for (index, path) in expander.leaves.into_iter().enumerate() {
            let metadata =
                signals
                    .get(&path)
                    .ok_or_else(|| FlyRulerError::InvalidJacobianQuery {
                        query_path: request.block_path.clone(),
                        reason: format!("unknown expanded leaf '{path}'"),
                    })?;
            let name = if matches!(
                metadata.kind,
                SignalKind::State | SignalKind::DiscreteState | SignalKind::Param
            ) {
                String::new()
            } else if path == request.wrt_path {
                "wrt".to_string()
            } else {
                format!("leaf_{index}")
            };
            leaf_inputs.push((path, name));
        }
        plans.push(JacobianPlan {
            request,
            expression,
            leaf_inputs,
        });
    }
    // `outputs` borrows expressions from `ir`. Finish all read-only dependency
    // analysis before mutating synthetic Blocks with their routed input ports.
    drop(outputs);
    for plan in &plans {
        add_leaf_ports(ir, &plan.request, &plan.leaf_inputs, &signals, &connections)?;
    }
    plans.sort_by(|left, right| left.request.block_path.cmp(&right.request.block_path));
    Ok(plans)
}

/// 只借用导数展开所需的表达式根。
///
/// `SystemIr::flatten_blocks()` 有意为通用编译器消费者返回拥有所有权的
/// Block。若在此使用它会克隆每个大型气动表达式，而此时我们甚至
/// 还不知道查询针对哪个输出。这个递归只读视图使准备开销与
/// 实际查询闭包成正比。
fn collect_query_sources<'a>(
    ir: &'a SystemIr,
    outputs: &mut HashMap<String, &'a ExprNode>,
    requests: &mut Vec<JacobianRequestIr>,
) {
    for (path, block) in &ir.blocks {
        for (name, expression) in &block.output_exprs {
            outputs.insert(make_port_path(path, name), expression);
        }
        if let Some(request) = &block.jacobian {
            requests.push(request.clone());
        }
    }
    for subsystem in ir.subsystems.values() {
        collect_query_sources(subsystem, outputs, requests);
    }
}

fn add_leaf_ports(
    ir: &mut SystemIr,
    request: &JacobianRequestIr,
    leaves: &[(String, String)],
    signals: &crate::ir::IrSignalIndex,
    connection_sources: &HashMap<String, String>,
) -> FlyRulerResult<()> {
    let Some((block, connections)) = find_query_block(ir, &request.block_path) else {
        return Err(FlyRulerError::InvalidJacobianQuery {
            query_path: request.block_path.clone(),
            reason: "synthetic Jacobian block is missing".into(),
        });
    };
    for (source_path, name) in leaves {
        if name.is_empty() {
            continue;
        }
        let metadata =
            signals
                .get(source_path)
                .ok_or_else(|| FlyRulerError::InvalidJacobianQuery {
                    query_path: request.block_path.clone(),
                    reason: format!("unknown expanded leaf '{source_path}'"),
                })?;
        let destination = make_port_path(&request.block_path, name);
        block.inputs.insert(
            name.clone(),
            PortDecl {
                name: name.clone(),
                path: destination.clone(),
                dim: metadata.dim,
                dtype: metadata.dtype,
                description: format!("Expanded Jacobian dependency: {source_path}"),
                unit: metadata.unit.clone(),
                kind: SignalKind::Input,
                manifold: metadata.manifold,
                default_value: None,
            },
        );
        let mut routed_source = source_path.clone();
        // `Expander::expand_signal` has already resolved ordinary operating-
        // point leaves to the public input boundary of `request.scope_path`.
        // Resolving those leaves again here would cross that boundary and
        // connect a parent/sibling producer directly to this nested Block.
        //
        // The sole exception is `wrt`: its expression identity deliberately
        // remains the originally requested Block input so codegen can replace
        // it with the independent differentiation variable. Its topology port
        // must therefore be routed upstream once, but only as far as the local
        // system input proxy.
        if source_path == &request.wrt_path && metadata.kind == SignalKind::Input {
            let mut visited = HashSet::new();
            while let Some(upstream) = connection_sources.get(&routed_source) {
                if !visited.insert(routed_source.clone()) {
                    return Err(FlyRulerError::InvalidJacobianQuery {
                        query_path: request.block_path.clone(),
                        reason: format!(
                            "connection cycle while routing Jacobian wrt leaf '{source_path}'"
                        ),
                    });
                }
                routed_source = upstream.clone();
                if signals.get(&routed_source).is_some_and(|source| {
                    source.kind == SignalKind::SystemInput
                        && routed_source
                            .split_once("::")
                            .is_some_and(|(owner, _name)| owner == request.scope_path)
                }) {
                    break;
                }
            }
        }
        connections.push(crate::ir::ConnectionIr {
            src: routed_source,
            dst: destination,
        });
    }
    Ok(())
}

fn find_query_block<'a>(
    ir: &'a mut SystemIr,
    block_path: &str,
) -> Option<(
    &'a mut crate::ir::BlockIr,
    &'a mut Vec<crate::ir::ConnectionIr>,
)> {
    if ir.blocks.contains_key(block_path) {
        let block = ir.blocks.get_mut(block_path)?;
        return Some((block, &mut ir.connections));
    }
    for subsystem in ir.subsystems.values_mut() {
        if let Some(found) = find_query_block(subsystem, block_path) {
            return Some(found);
        }
    }
    None
}
