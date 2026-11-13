//! 物化器 —— SystemIR → Topology。
//!
//! 六步流程：
//! 1. 在拓扑中创建系统输入
//! 2. 将复杂系统输出 lowering 为合成的 Expr 块
//! 3. 物化块 —— 在拓扑中注册端口
//! 4. 创建连接
//! 5. 创建系统输出
//! 6. 收集参数默认值

use std::collections::HashMap;

use crate::compiler::artifact::BlockProgram;
use crate::compiler::layout::EffectLayout;
use crate::error::{FlyRulerError, FlyRulerResult};
use crate::ids::{BlockId, PortId, SystemId};
use crate::ir::interface::BlockInterface;
use crate::ir::kind::SignalKind;
use crate::ir::{ExprNode, PortIr, SystemIr};
use crate::model::path::{ROOT_NAME, block_local_name, make_block_path, make_port_path};
use crate::model::{DType, Dimension, Manifold, Topology};

fn sorted_names<T>(items: &HashMap<String, T>) -> Vec<String> {
    let mut names: Vec<String> = items.keys().cloned().collect();
    names.sort();
    names
}

/// 物化结果：生成的拓扑及其信号到端口的映射与元数据。
pub struct MaterializationResult {
    pub topology: Topology,
    pub signal_to_port: HashMap<String, PortId>,
    pub port_metadata: HashMap<String, PortIr>,
    pub block_interfaces: HashMap<String, BlockInterface>,
    pub param_defaults: HashMap<String, serde_json::Value>,
    pub state_defaults: HashMap<String, serde_json::Value>,
    pub discrete_state_defaults: HashMap<String, serde_json::Value>,
}

#[allow(clippy::too_many_arguments)]
fn make_port_ir(
    name: &str,
    path: &str,
    dim: Dimension,
    dtype: DType,
    desc: &str,
    unit: &str,
    kind: SignalKind,
    manifold: Manifold,
    default: Option<serde_json::Value>,
) -> PortIr {
    PortIr {
        name: name.to_string(),
        path: path.to_string(),
        dim,
        dtype,
        description: desc.to_string(),
        unit: unit.to_string(),
        expr: None,
        expr_id: None,
        signal_kind: Some(kind),
        default_value: default,
        manifold: Some(manifold),
    }
}

pub(crate) fn materialize(ir: &SystemIr) -> FlyRulerResult<MaterializationResult> {
    let mut topology = Topology::new();
    let root_id = topology.get_root_id();

    let mut signal_to_port: HashMap<String, PortId> = HashMap::new();
    let mut port_metadata: HashMap<String, PortIr> = HashMap::new();
    let mut block_interfaces: HashMap<String, BlockInterface> = HashMap::new();
    let mut param_defaults: HashMap<String, serde_json::Value> = HashMap::new();

    if ir.has_subsystems() {
        // --- Recursive path (new) ---
        materialize_system(
            ir,
            &mut topology,
            root_id,
            &mut signal_to_port,
            &mut port_metadata,
            &mut block_interfaces,
            ROOT_NAME,
        )?;

        // Process ALL connections (including from subsystems) after every
        // PortId is registered.
        let all_conns = ir.all_connections();
        for conn in all_conns {
            if let (Some(&src), Some(&dst)) =
                (signal_to_port.get(&conn.src), signal_to_port.get(&conn.dst))
            {
                topology.connect(src, dst)?;
            } else {
                return Err(FlyRulerError::BuilderError {
                    message: format!(
                        "Connection references unknown port: {} -> {}",
                        conn.src, conn.dst
                    ),
                });
            }
        }

        // Collect param defaults recursively.
        collect_param_defaults(ir, &mut param_defaults);
    } else {
        // --- Flat path (existing, unchanged) ---
        // Step 1: system inputs
        for port_ir in &ir.system_inputs {
            let pid =
                topology.add_input_to_system(root_id, &port_ir.name, port_ir.dim, port_ir.dtype)?;
            signal_to_port.insert(port_ir.path.clone(), pid);
            port_metadata.insert(port_ir.path.clone(), port_ir.clone());
        }

        // Step 2: materialize blocks
        for path in sorted_names(&ir.blocks) {
            let block_ir = &ir.blocks[&path];
            let local_name = block_local_name(&path).to_string();
            let block_id = topology.add_block(root_id, &local_name)?;
            register_block_ports(
                &mut topology,
                block_id,
                &path,
                block_ir,
                &mut signal_to_port,
                &mut port_metadata,
                &mut block_interfaces,
            )?;
        }

        // Step 3: system outputs
        for port_ir in &ir.system_outputs {
            let out_pid = topology.add_output_to_system(
                root_id,
                &port_ir.name,
                port_ir.dim,
                port_ir.dtype,
            )?;
            signal_to_port.insert(port_ir.path.clone(), out_pid);
            port_metadata.insert(port_ir.path.clone(), port_ir.clone());
        }

        // Step 4: connections
        for conn in &ir.connections {
            if let (Some(&src), Some(&dst)) =
                (signal_to_port.get(&conn.src), signal_to_port.get(&conn.dst))
            {
                topology.connect(src, dst)?;
            }
        }

        // Step 6: param defaults
        for (block_path, block_ir) in &ir.blocks {
            let iface = BlockInterface::from_block_ir(block_ir);
            for (name, spec) in &iface.params {
                if let Some(ref val) = spec.default {
                    param_defaults.insert(make_port_path(block_path, name), val.clone());
                }
            }
        }
    }

    let mut state_defaults = HashMap::new();
    let mut discrete_state_defaults = HashMap::new();
    collect_state_defaults(ir, &mut state_defaults, &mut discrete_state_defaults);

    Ok(MaterializationResult {
        topology,
        signal_to_port,
        port_metadata,
        block_interfaces,
        param_defaults,
        state_defaults,
        discrete_state_defaults,
    })
}

/// 从 SystemIR 与子系统递归收集连续/离散状态初值，不与参数默认值混合。
fn collect_state_defaults(
    ir: &SystemIr,
    state_defaults: &mut HashMap<String, serde_json::Value>,
    discrete_state_defaults: &mut HashMap<String, serde_json::Value>,
) {
    for block_ir in ir.blocks.values() {
        for port in block_ir.states.values() {
            if let Some(value) = &port.default_value {
                state_defaults.insert(port.path.clone(), value.clone());
            }
        }
        for port in block_ir.discrete_states.values() {
            if let Some(value) = &port.default_value {
                discrete_state_defaults.insert(port.path.clone(), value.clone());
            }
        }
    }
    for sub_ir in ir.subsystems.values() {
        collect_state_defaults(sub_ir, state_defaults, discrete_state_defaults);
    }
}

// ---------------------------------------------------------------------------
// Recursive materializer (new)
// ---------------------------------------------------------------------------

/// 将 `SystemIr`（及其子系统）递归物化为 `Topology`。
///
/// 块被加入 `parent_id`，子系统通过 `topo.add_subsystem()` 成为
/// `parent_id` 的子级，所有端口注册都以完整路径写入共享的
/// `signal_to_port` / `port_metadata` 映射。
fn materialize_system(
    ir: &SystemIr,
    topo: &mut Topology,
    parent_id: SystemId,
    signal_to_port: &mut HashMap<String, PortId>,
    port_metadata: &mut HashMap<String, PortIr>,
    block_interfaces: &mut HashMap<String, BlockInterface>,
    system_path: &str,
) -> FlyRulerResult<()> {
    // 1. System inputs (for THIS system, not just root)
    for port_ir in &ir.system_inputs {
        let pid = topo.add_input_to_system(parent_id, &port_ir.name, port_ir.dim, port_ir.dtype)?;
        signal_to_port.insert(port_ir.path.clone(), pid);
        port_metadata.insert(port_ir.path.clone(), port_ir.clone());
    }

    // 2. Materialize blocks (local_key is already a full path like "Root.inner.Block1")
    for local_key in sorted_names(&ir.blocks) {
        let block_ir = &ir.blocks[&local_key];
        let local_name = block_local_name(&local_key).to_string();
        let block_id = topo.add_block(parent_id, &local_name)?;
        register_block_ports(
            topo,
            block_id,
            &local_key,
            block_ir,
            signal_to_port,
            port_metadata,
            block_interfaces,
        )?;
    }

    // 3. Recursively materialize child subsystems
    for sub_name in sorted_names(&ir.subsystems) {
        let sub_ir = &ir.subsystems[&sub_name];
        let sub_id = topo.add_subsystem(Some(parent_id), &sub_name)?;
        let sub_path = make_block_path(system_path, &sub_name);
        materialize_system(
            sub_ir,
            topo,
            sub_id,
            signal_to_port,
            port_metadata,
            block_interfaces,
            &sub_path,
        )?;
    }

    // 4. System outputs (after subsystems so port paths exist)
    for port_ir in &ir.system_outputs {
        let pid =
            topo.add_output_to_system(parent_id, &port_ir.name, port_ir.dim, port_ir.dtype)?;
        signal_to_port.insert(port_ir.path.clone(), pid);
        port_metadata.insert(port_ir.path.clone(), port_ir.clone());
    }

    Ok(())
}

// ---------------------------------------------------------------------------
// Shared helpers
// ---------------------------------------------------------------------------

/// 将单个块的所有端口注册到共享映射中。
#[allow(clippy::too_many_arguments)]
fn register_block_ports(
    topo: &mut Topology,
    block_id: BlockId,
    block_path: &str,
    block_ir: &crate::ir::BlockIr,
    signal_to_port: &mut HashMap<String, PortId>,
    port_metadata: &mut HashMap<String, PortIr>,
    block_interfaces: &mut HashMap<String, BlockInterface>,
) -> FlyRulerResult<()> {
    let interface = BlockInterface::from_block_ir(block_ir);
    block_interfaces.insert(block_path.to_string(), interface.clone());

    for name in sorted_names(&interface.inputs) {
        let spec = &interface.inputs[&name];
        let pid = topo.add_input_to_block(block_id, &name, spec.dim, spec.dtype)?;
        let p = make_port_path(block_path, &name);
        signal_to_port.insert(p.clone(), pid);
        port_metadata.insert(
            p.clone(),
            make_port_ir(
                &name,
                &p,
                spec.dim,
                spec.dtype,
                &spec.description,
                &spec.unit,
                SignalKind::Input,
                Manifold::Euclidean,
                None,
            ),
        );
    }
    for name in sorted_names(&interface.outputs) {
        let spec = &interface.outputs[&name];
        let pid = topo.add_output_to_block(block_id, &name, spec.dim, spec.dtype, spec.source)?;
        let p = make_port_path(block_path, &name);
        signal_to_port.insert(p.clone(), pid);
        port_metadata.insert(
            p.clone(),
            make_port_ir(
                &name,
                &p,
                spec.dim,
                spec.dtype,
                &spec.description,
                &spec.unit,
                SignalKind::Output,
                Manifold::Euclidean,
                None,
            ),
        );
    }
    for name in sorted_names(&interface.states) {
        let spec = &interface.states[&name];
        let pid = topo.add_state_to_block(block_id, &name, spec.dim, spec.manifold, spec.dtype)?;
        let p = make_port_path(block_path, &name);
        signal_to_port.insert(p.clone(), pid);
        port_metadata.insert(
            p.clone(),
            make_port_ir(
                &name,
                &p,
                spec.dim,
                spec.dtype,
                &spec.description,
                &spec.unit,
                SignalKind::State,
                spec.manifold,
                block_ir.states[&name].default_value.clone(),
            ),
        );
    }
    for name in sorted_names(&interface.discrete_states) {
        let spec = &interface.discrete_states[&name];
        let pid = topo.add_discrete_state_to_block(block_id, &name, spec.dim, spec.dtype)?;
        let p = make_port_path(block_path, &name);
        signal_to_port.insert(p.clone(), pid);
        port_metadata.insert(
            p.clone(),
            make_port_ir(
                &name,
                &p,
                spec.dim,
                spec.dtype,
                &spec.description,
                &spec.unit,
                SignalKind::DiscreteState,
                Manifold::Euclidean,
                block_ir.discrete_states[&name].default_value.clone(),
            ),
        );
    }
    for name in sorted_names(&interface.params) {
        let spec = &interface.params[&name];
        let pid = topo.add_param_to_block(block_id, &name, spec.dim, spec.dtype)?;
        let p = make_port_path(block_path, &name);
        signal_to_port.insert(p.clone(), pid);
        port_metadata.insert(
            p.clone(),
            make_port_ir(
                &name,
                &p,
                spec.dim,
                spec.dtype,
                &spec.description,
                &spec.unit,
                SignalKind::Param,
                Manifold::Euclidean,
                spec.default.clone(),
            ),
        );
    }
    Ok(())
}

/// 从 SystemIR 及其子系统递归收集参数默认值。
fn collect_param_defaults(ir: &SystemIr, param_defaults: &mut HashMap<String, serde_json::Value>) {
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for (name, spec) in &iface.params {
            if let Some(ref val) = spec.default {
                param_defaults.insert(make_port_path(block_path, name), val.clone());
            }
        }
    }
    for sub_ir in ir.subsystems.values() {
        collect_param_defaults(sub_ir, param_defaults);
    }
}

// ---------------------------------------------------------------------------
// Effect layout — walks flat & recursive IR
// ---------------------------------------------------------------------------
/// 从 SystemIR 构建效应布局。
///
/// 按完整公开路径的字典序分配槽位，覆盖普通 Block、系统级提升与递归子系统。
/// 每个效应的形状通过遍历其表达式树到最外层的
/// `ExprNode::Expr.shape` 或 `ExprNode::Literal.shape` 推断。
pub(crate) fn build_effect_layout(ir: &SystemIr) -> FlyRulerResult<EffectLayout> {
    let mut declarations = Vec::new();
    collect_effect_layout(ir, &mut declarations)?;
    // 先收集公开路径再全局排序，不能让 Block/子系统的哈希顺序成为扁平 ABI。
    declarations.sort_by(|left, right| left.0.cmp(&right.0));
    let mut effects = EffectLayout::new();
    for (path, shape, metadata) in declarations {
        effects.add(path.clone(), shape);
        effects.set_metadata(path, metadata);
    }
    Ok(effects)
}

fn collect_effect_layout(
    ir: &SystemIr,
    effects: &mut Vec<(String, Dimension, crate::ir::system::EffectMetadata)>,
) -> FlyRulerResult<()> {
    for (block_path, block_ir) in &ir.blocks {
        for (effect_name, node) in &block_ir.effects {
            let public_path = block_ir
                .effect_output_paths
                .get(effect_name)
                .cloned()
                .unwrap_or_else(|| make_port_path(block_path, effect_name));
            let inferred = crate::ir::metadata::infer_expr_meta(node).map_err(|error| {
                FlyRulerError::BuilderError {
                    message: format!("effect {public_path}: {}", error.reason),
                }
            })?;
            let inferred = inferred.ok_or_else(|| FlyRulerError::BuilderError {
                message: format!(
                    "effect {public_path}: expression shape/type could not be inferred"
                ),
            })?;
            let shape = inferred.dim;
            let dtype = inferred.dtype;
            let metadata = block_ir
                .effect_metadata
                .get(effect_name)
                .cloned()
                .unwrap_or_else(|| crate::ir::system::EffectMetadata {
                    dtype,
                    ..Default::default()
                });
            if metadata.dtype != dtype {
                return Err(FlyRulerError::BuilderError {
                    message: format!("effect {public_path}: dtype does not match expression"),
                });
            }
            effects.push((public_path, shape, metadata));
        }
    }
    for sub_ir in ir.subsystems.values() {
        collect_effect_layout(sub_ir, effects)?;
    }
    Ok(())
}

/// 从类型化 SystemIR 构建按路径索引的运行时表达式程序。
pub(crate) fn build_block_programs(ir: &SystemIr) -> HashMap<String, BlockProgram> {
    let flat_blocks = ir.flatten_blocks();
    let mut programs = HashMap::new();
    for (block_path, block_ir) in &flat_blocks {
        let interface = BlockInterface::from_block_ir(block_ir);
        let mut program = BlockProgram {
            path: block_path.clone(),
            dynamics: block_ir.dynamics.clone(),
            next_step: block_ir.next_step.clone(),
            next_step_sample_at: block_ir.next_step_sample_at.clone(),
            constraints: block_ir.constraints.clone(),
            effects: block_ir.effects.clone(),
            effect_output_paths: block_ir
                .effects
                .keys()
                .map(|name| {
                    (
                        name.clone(),
                        block_ir
                            .effect_output_paths
                            .get(name)
                            .cloned()
                            .unwrap_or_else(|| make_port_path(block_path, name)),
                    )
                })
                .collect(),
            ..BlockProgram::default()
        };

        for (name, expr) in &block_ir.output_exprs {
            match interface.outputs.get(name).map(|spec| spec.source) {
                Some(crate::model::OutputSource::Input) => {
                    program.input_outputs.insert(name.clone(), expr.clone());
                }
                _ => {
                    program.state_outputs.insert(name.clone(), expr.clone());
                }
            }
        }
        if block_ir.jacobian.is_some() {
            // Execution slicing only needs to know that the synthetic result
            // depends on every query input. Backend codegen replaces this
            // placeholder list with the compiled derivative program.
            let items = block_ir
                .inputs
                .values()
                .map(|port| ExprNode::Signal {
                    name: port.name.clone(),
                    path: port.path.clone(),
                    signal_kind: crate::ir::SignalKind::Input,
                    dim: port.dim,
                    dtype: port.dtype,
                    unit: port.unit.clone(),
                    description: port.description.clone(),
                    expr: None,
                    expr_id: None,
                })
                .collect();
            program
                .input_outputs
                .insert("value".into(), ExprNode::List { items });
        }
        programs.insert(block_path.clone(), program);
    }
    programs
}

#[cfg(test)]
mod effects_layout_tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn effects_abi_sorts_public_paths_across_recursive_scopes() {
        let mut ir: SystemIr = serde_json::from_value(json!({
            "schema": "fly-ruler.system-ir", "name": "Root",
            "blocks": {"Root.hidden": {"name": "hidden", "type_id": "Effect"}},
            "subsystems": {"Root.child": {
                "schema": "fly-ruler.system-ir", "name": "child",
                "blocks": {"Root.child.leaf": {"name": "leaf", "type_id": "Probe"}}
            }}
        }))
        .unwrap();
        let literal = |shape| {
            let value = match shape {
                Dimension::Scalar() => json!(0.0),
                Dimension::Vector(n) => json!(vec![0.0; n]),
                Dimension::Matrix(rows, columns) => json!(vec![vec![0.0; columns]; rows]),
            };
            ExprNode::Literal {
                dtype: DType::Float,
                shape,
                value,
            }
        };
        let block = ir.blocks.get_mut("Root.hidden").unwrap();
        block
            .effects
            .insert("first".into(), literal(Dimension::Scalar()));
        block
            .effects
            .insert("second".into(), literal(Dimension::Scalar()));
        // 把实际哈希遍历顺序映射为 z、a，保证未排序实现必红而不依赖随机种子。
        let keys: Vec<_> = block.effects.keys().cloned().collect();
        block
            .effects
            .insert(keys[0].clone(), literal(Dimension::Vector(2)));
        block
            .effect_output_paths
            .insert(keys[0].clone(), "Root::z".into());
        block
            .effect_output_paths
            .insert(keys[1].clone(), "Root::a".into());
        ir.subsystems
            .get_mut("Root.child")
            .unwrap()
            .blocks
            .get_mut("Root.child.leaf")
            .unwrap()
            .effects
            .insert("matrix".into(), literal(Dimension::Matrix(2, 3)));
        let layout = build_effect_layout(&ir).unwrap();
        let entries: Vec<_> = layout.iter().collect();
        assert_eq!(
            entries,
            vec![
                ("Root.child.leaf::matrix", 0, Dimension::Matrix(2, 3)),
                ("Root::a", 6, Dimension::Scalar()),
                ("Root::z", 7, Dimension::Vector(2)),
            ]
        );
        assert_eq!(layout.total_size(), 9);
    }
}
