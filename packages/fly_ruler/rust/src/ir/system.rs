use std::collections::{BTreeMap, HashMap};

use serde::{Deserialize, Serialize};

use super::expr::ExprNode;
use super::kind::ResourceKind;
use super::port::{PortDecl, PortIr};
use super::serde_helpers::{
    deserialize_dim_opt, deserialize_dim_vec, serialize_dim_opt, serialize_dim_vec,
};
use crate::model::path::{BLOCK_SEPARATOR, ROOT_NAME, make_block_path};
use crate::model::types::SO3Representation;
use crate::model::{Dimension, Manifold};

/// 持久诊断量的语义元数据，不参与端口连接或状态更新。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct EffectMetadata {
    /// 表达式的逻辑类型，不规定数值缓冲区的存储精度。
    pub dtype: crate::model::DType,
    /// 用户声明的物理单位。
    pub unit: String,
    /// 用户声明的诊断含义。
    pub description: String,
}

// ---------------------------------------------------------------------------
// Top-level SystemIr
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct SystemIr {
    #[serde(rename = "schema")]
    pub schema_: String,
    pub name: String,
    /// 面向使用者的声明说明；旧 IR 未提供时为空串。
    #[serde(default)]
    pub description: String,
    #[serde(default)]
    pub blocks: HashMap<String, BlockIr>,
    #[serde(default)]
    pub subsystems: HashMap<String, SystemIr>,
    #[serde(default)]
    pub connections: Vec<ConnectionIr>,
    #[serde(default)]
    pub system_inputs: Vec<PortIr>,
    #[serde(default)]
    pub system_outputs: Vec<PortIr>,
    #[serde(default)]
    pub resources: HashMap<String, ResourceIr>,
    /// 顶层整树诊断目录；旧声明没有完整目录。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub effect_catalog: Option<BTreeMap<String, String>>,
}

impl SystemIr {
    /// 统计实际存储节点；小型信号包装分别计数，共享表达式体跨根只计一次。
    pub fn stored_expression_nodes(&self) -> usize {
        fn collect(ir: &SystemIr, seen: &mut std::collections::HashSet<usize>) {
            for block in ir.blocks.values() {
                for expressions in [
                    &block.output_exprs,
                    &block.dynamics,
                    &block.next_step,
                    &block.constraints,
                    &block.effects,
                ] {
                    for root in expressions.values() {
                        seen.extend(root.walk().map(|n| n as *const ExprNode as usize));
                    }
                }
            }
            for port in ir.system_inputs.iter().chain(&ir.system_outputs) {
                if let Some(root) = &port.expr {
                    seen.extend(root.walk().map(|n| n as *const ExprNode as usize));
                }
            }
            for subsystem in ir.subsystems.values() {
                collect(subsystem, seen);
            }
        }
        let mut seen = std::collections::HashSet::new();
        collect(self, &mut seen);
        seen.len()
    }

    /// 检查该 IR 是否包含任何嵌套子系统。
    pub fn has_subsystems(&self) -> bool {
        !self.subsystems.is_empty()
    }

    /// 递归展平所有块（含子系统的块）为以完整路径（如 `"Root.wind.shear"`）
    /// 为键的单个 `HashMap`。
    pub fn flatten_blocks(&self) -> HashMap<String, BlockIr> {
        let mut out = HashMap::new();
        collect_blocks(self, ROOT_NAME, &mut out);
        out
    }

    /// 递归收集该系统及其子系统的全部连接。
    pub fn all_connections(&self) -> Vec<&ConnectionIr> {
        let mut out: Vec<&ConnectionIr> = self.connections.iter().collect();
        for sub in self.subsystems.values() {
            out.extend(sub.all_connections());
        }
        out
    }

    /// 递归收集全部 system_inputs（含子系统的）。
    pub fn all_system_inputs(&self) -> Vec<&PortIr> {
        let mut out: Vec<&PortIr> = self.system_inputs.iter().collect();
        for sub in self.subsystems.values() {
            out.extend(sub.all_system_inputs());
        }
        out
    }

    /// 递归收集全部 system_outputs（含子系统的）。
    pub fn all_system_outputs(&self) -> Vec<&PortIr> {
        let mut out: Vec<&PortIr> = self.system_outputs.iter().collect();
        for sub in self.subsystems.values() {
            out.extend(sub.all_system_outputs());
        }
        out
    }

    /// 递归收集全部资源（含子系统的）。
    pub fn all_resources(&self) -> HashMap<String, ResourceIr> {
        let mut out: HashMap<String, ResourceIr> = self.resources.clone();
        for sub in self.subsystems.values() {
            out.extend(sub.all_resources());
        }
        out
    }
}

/// 内部辅助：递归遍历 `SystemIr`，并以完整的
/// `parent_path . local_key` 为键插入块。
fn collect_blocks(ir: &SystemIr, system_path: &str, out: &mut HashMap<String, BlockIr>) {
    for (local_key, block_ir) in &ir.blocks {
        // Keys are always full paths already (set by builder.begin_block),
        // regardless of root or nested system context.
        let full_path = if system_path == ROOT_NAME
            && (local_key.contains(BLOCK_SEPARATOR) || local_key.starts_with("Root."))
        {
            local_key.clone()
        } else {
            // local_key is already a full path (e.g. "Root.inner.Block1");
            // do NOT prepend system_path again.
            local_key.clone()
        };
        out.insert(full_path, block_ir.clone());
    }
    for (sub_name, sub_ir) in &ir.subsystems {
        let sub_path = make_block_path(system_path, sub_name);
        collect_blocks(sub_ir, &sub_path, out);
    }
}

/// Candidate sampling instant; all discrete updates commit after the flow.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum SampleAt {
    Start,
    #[default]
    End,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct BlockIr {
    pub name: String,
    /// 面向使用者的声明说明；旧 IR 未提供时为空串。
    #[serde(default)]
    pub description: String,
    pub type_id: String,
    #[serde(default)]
    pub config: serde_json::Value,
    #[serde(default)]
    pub inputs: HashMap<String, PortDecl>,
    #[serde(default)]
    pub states: HashMap<String, PortDecl>,
    #[serde(default)]
    pub discrete_states: HashMap<String, PortDecl>,
    #[serde(default)]
    pub params: HashMap<String, PortDecl>,
    #[serde(default)]
    pub outputs: HashMap<String, PortDecl>,
    #[serde(default)]
    pub output_exprs: HashMap<String, ExprNode>,
    #[serde(default)]
    pub dynamics: HashMap<String, ExprNode>,
    #[serde(default)]
    pub next_step: HashMap<String, ExprNode>,
    #[serde(default)]
    pub next_step_sample_at: HashMap<String, crate::ir::system::SampleAt>,
    #[serde(default)]
    pub constraints: HashMap<String, ExprNode>,
    #[serde(default)]
    pub effects: HashMap<String, ExprNode>,
    /// 以局部诊断名索引，与 effects 中的表达式共享身份。
    #[serde(default)]
    pub effect_metadata: HashMap<String, EffectMetadata>,
    /// 效果表达式的可选公开路径覆盖。
    ///
    /// 普通 Block 效果省略该字段并使用 `<block>::<name>`。
    /// 系统级效果在合成 Block 中执行，但保留声明系统路径，
    /// 例如 `Root.controller::cost`。
    #[serde(default)]
    pub effect_output_paths: HashMap<String, String>,
    /// 附加到合成 Jacobian 块的编译器查询。普通用户块从不会
    /// 填充该字段。把查询保留在块上可使其拓扑可见，而无需
    /// 假装微分是一种局部表达式运算。
    #[serde(default)]
    pub jacobian: Option<JacobianRequestIr>,
}

/// Python 声明期记录的延迟系统级导数请求。
///
/// `output_path` 与 `wrt_path` 命名物理 SystemIR 信号。编译器只在
/// 完整根系统组装完成后才解析代理端口并展开输出依赖图。SO3 表示
/// 在此记录，使存储维度不会泄漏到公开的切空间 Jacobian。
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct JacobianRequestIr {
    pub name: String,
    pub scope_path: String,
    pub block_path: String,
    pub result_path: String,
    pub output_path: String,
    pub wrt_path: String,
    #[serde(
        serialize_with = "super::serde_helpers::serialize_dim",
        deserialize_with = "super::serde_helpers::deserialize_dim"
    )]
    pub output_dim: Dimension,
    #[serde(
        serialize_with = "super::serde_helpers::serialize_dim",
        deserialize_with = "super::serde_helpers::deserialize_dim"
    )]
    pub wrt_dim: Dimension,
    pub output_manifold: Manifold,
    pub wrt_manifold: Manifold,
    pub output_representation: Option<SO3Representation>,
    pub wrt_representation: Option<SO3Representation>,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct ConnectionIr {
    pub src: String,
    pub dst: String,
}

// ---------------------------------------------------------------------------
// ResourceIr
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ResourceIr {
    pub path: String,
    pub name: String,
    pub kind: ResourceKind,
    #[serde(default)]
    pub data: serde_json::Value,
    #[serde(default)]
    #[serde(
        serialize_with = "serialize_dim_vec",
        deserialize_with = "deserialize_dim_vec"
    )]
    pub input_dims: Vec<Dimension>,
    #[serde(default)]
    #[serde(
        serialize_with = "serialize_dim_opt",
        deserialize_with = "deserialize_dim_opt"
    )]
    pub output_dim: Option<Dimension>,
    #[serde(default)]
    #[serde(
        serialize_with = "serialize_dim_opt",
        deserialize_with = "deserialize_dim_opt"
    )]
    pub value_shape: Option<Dimension>,
    #[serde(default)]
    #[serde(
        serialize_with = "serialize_dim_opt",
        deserialize_with = "deserialize_dim_opt"
    )]
    pub grid_shape: Option<Dimension>,
    #[serde(default)]
    pub method: Option<String>,
    #[serde(default)]
    pub n_out: Option<usize>,
    #[serde(default)]
    #[serde(
        serialize_with = "serialize_dim_opt",
        deserialize_with = "deserialize_dim_opt"
    )]
    pub output_shape: Option<Dimension>,
}

#[cfg(test)]
mod tests {
    use crate::ir::kind::{ResourceKind, SignalKind};
    use crate::model::{DType, Dimension, Manifold};

    use super::*;

    #[test]
    fn test_deserialize_system_ir_header() {
        let json = r#"{
          "schema": "fly-ruler.system-ir",
          "name": "test_system"
        }"#;
        let ir: SystemIr = serde_json::from_str(json).unwrap();
        assert_eq!(ir.schema_, "fly-ruler.system-ir");
        assert_eq!(ir.name, "test_system");
        assert_eq!(ir.description, "");
    }

    #[test]
    fn test_deserialize_block_ir() {
        let json = r#"{
          "schema": "fly-ruler.system-ir",
          "name": "test",
          "blocks": {
            "Root.b1": {
              "name": "b1",
              "type_id": "MyBlock"
            }
          }
        }"#;
        let ir: SystemIr = serde_json::from_str(json).unwrap();
        assert_eq!(ir.blocks.len(), 1);
        assert_eq!(ir.blocks["Root.b1"].type_id, "MyBlock");
        assert_eq!(ir.blocks["Root.b1"].description, "");
    }

    #[test]
    fn test_deserialize_port_ir_strong_types() {
        let json = r#"{
          "name": "x",
          "path": "Root.plant::x",
          "dim": [3],
          "dtype": "Float",
          "signal_kind": "state",
          "manifold": "Euclidean"
        }"#;
        let p: PortIr = serde_json::from_str(json).unwrap();
        assert_eq!(p.dim, Dimension::Vector(3));
        assert_eq!(p.dtype, DType::Float);
        assert_eq!(p.signal_kind, Some(SignalKind::State));
        assert_eq!(p.manifold, Some(Manifold::Euclidean));
    }

    #[test]
    fn test_deserialize_port_ir_default_manifold() {
        let json = r#"{
          "name": "u",
          "path": "Root.a::u",
          "dim": [1],
          "dtype": "Float",
          "signal_kind": "input"
        }"#;
        let p: PortIr = serde_json::from_str(json).unwrap();
        assert_eq!(p.dim, Dimension::Scalar());
        assert_eq!(p.signal_kind, Some(SignalKind::Input));
        assert_eq!(p.manifold, None);
    }

    #[test]
    fn test_deserialize_expr_node_signal() {
        let json = r#"{
          "kind": "signal",
          "name": "x",
          "path": "Root.plant::x",
          "signal_kind": "state",
          "dim": [3],
          "dtype": "Float",
          "unit": "m",
          "description": "position"
        }"#;
        let node: ExprNode = serde_json::from_str(json).unwrap();
        assert!(node.is_signal());
        assert_eq!(node.signal_kind(), Some(SignalKind::State));
    }

    #[test]
    fn test_deserialize_expr_nested_with_strong_types() {
        let json = r#"{
          "kind": "expr",
          "op": "add",
          "args": [
            {
              "kind": "signal",
              "name": "x",
              "path": "Root.plant::x",
              "signal_kind": "state",
              "dim": [2],
              "dtype": "Float"
            },
            {
              "kind": "literal",
              "dtype": "Float",
              "shape": [],
              "value": 1.0
            }
          ]
        }"#;
        let node: ExprNode = serde_json::from_str(json).unwrap();
        assert!(node.is_expr());
        assert_eq!(node.op(), Some("add"));
        let args = node.args().unwrap();
        assert_eq!(args.len(), 2);
    }

    #[test]
    fn test_deserialize_literal_dimension() {
        let json = r#"{
          "kind": "literal",
          "dtype": "Float",
          "shape": [2, 3],
          "value": [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]
        }"#;
        let node: ExprNode = serde_json::from_str(json).unwrap();
        match node {
            ExprNode::Literal { shape, .. } => assert_eq!(shape, Dimension::Matrix(2, 3)),
            _ => panic!("expected literal"),
        }
    }

    #[test]
    fn test_deserialize_resource_strong_kind() {
        let json = r#"{
          "schema": "fly-ruler.system-ir",
          "name": "test",
          "resources": {
            "Root::interp": {
              "path": "Root::interp",
              "name": "interp",
              "kind": "interpolator",
              "data": {},
              "input_dims": [[2], [1]],
              "method": "linear"
            }
          }
        }"#;
        let ir: SystemIr = serde_json::from_str(json).unwrap();
        let r = &ir.resources["Root::interp"];
        assert_eq!(r.kind, ResourceKind::Interpolator);
        assert_eq!(
            r.input_dims,
            vec![Dimension::Vector(2), Dimension::Scalar()]
        );
    }
}

#[cfg(test)]
mod sampling_tests {
    use super::{BlockIr, SampleAt};

    #[test]
    fn legacy_ir_has_no_step_start_rules() {
        let block: BlockIr = serde_json::from_value(serde_json::json!({
            "name": "memory", "type_id": "Memory"
        }))
        .unwrap();
        assert!(block.next_step_sample_at.is_empty());
        assert_eq!(SampleAt::default(), SampleAt::End);
    }

    #[test]
    fn rule_phase_round_trips_and_rejects_unknown_values() {
        let mut value = serde_json::json!({
            "name": "memory", "type_id": "Memory",
            "next_step_sample_at": {"Root.memory::h": "start", "Root.memory::c": "end"}
        });
        let block: BlockIr = serde_json::from_value(value.clone()).unwrap();
        assert_eq!(block.next_step_sample_at["Root.memory::h"], SampleAt::Start);
        assert_eq!(block.next_step_sample_at["Root.memory::c"], SampleAt::End);
        let restored: BlockIr =
            serde_json::from_str(&serde_json::to_string(&block).unwrap()).unwrap();
        assert_eq!(restored.next_step_sample_at, block.next_step_sample_at);
        value["next_step_sample_at"]["Root.memory::h"] = serde_json::json!("middle");
        assert!(serde_json::from_value::<BlockIr>(value).is_err());
    }
}
