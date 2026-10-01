use std::collections::HashMap;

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

// ---------------------------------------------------------------------------
// Top-level SystemIr
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct SystemIr {
    #[serde(rename = "schema")]
    pub schema_: String,
    pub name: String,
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
}

impl SystemIr {
    /// Check whether this IR contains any nested subsystems.
    pub fn has_subsystems(&self) -> bool {
        !self.subsystems.is_empty()
    }

    /// Recursively flatten all blocks (including from subsystems) into a
    /// single `HashMap` keyed by full path (e.g. `"Root.wind.shear"`).
    pub fn flatten_blocks(&self) -> HashMap<String, BlockIr> {
        let mut out = HashMap::new();
        collect_blocks(self, ROOT_NAME, &mut out);
        out
    }

    /// Recursively collect all connections from this system and its subsystems.
    pub fn all_connections(&self) -> Vec<&ConnectionIr> {
        let mut out: Vec<&ConnectionIr> = self.connections.iter().collect();
        for sub in self.subsystems.values() {
            out.extend(sub.all_connections());
        }
        out
    }

    /// Recursively collect all system_inputs (including from subsystems).
    pub fn all_system_inputs(&self) -> Vec<&PortIr> {
        let mut out: Vec<&PortIr> = self.system_inputs.iter().collect();
        for sub in self.subsystems.values() {
            out.extend(sub.all_system_inputs());
        }
        out
    }

    /// Recursively collect all system_outputs (including from subsystems).
    pub fn all_system_outputs(&self) -> Vec<&PortIr> {
        let mut out: Vec<&PortIr> = self.system_outputs.iter().collect();
        for sub in self.subsystems.values() {
            out.extend(sub.all_system_outputs());
        }
        out
    }

    /// Recursively collect all resources (including from subsystems).
    pub fn all_resources(&self) -> HashMap<String, ResourceIr> {
        let mut out: HashMap<String, ResourceIr> = self.resources.clone();
        for sub in self.subsystems.values() {
            out.extend(sub.all_resources());
        }
        out
    }
}

/// Internal helper: recursively walk `SystemIr` and insert blocks with full
/// `parent_path . local_key` keys.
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

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct BlockIr {
    pub name: String,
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
    pub constraints: HashMap<String, ExprNode>,
    #[serde(default)]
    pub effects: HashMap<String, ExprNode>,
    /// Optional public path override for an effect expression.
    ///
    /// Ordinary Block effects omit this entry and use `<block>::<name>`.
    /// System-level effects execute in a synthetic Block but retain the
    /// declaring system path, for example `Root.controller::cost`.
    #[serde(default)]
    pub effect_output_paths: HashMap<String, String>,
    /// Compiler query attached to a synthetic Jacobian block. Ordinary user
    /// blocks never populate this field. Keeping the query on the block makes
    /// its topology visible without pretending differentiation is a local
    /// expression operation.
    #[serde(default)]
    pub jacobian: Option<JacobianRequestIr>,
}

/// Deferred system-level derivative request recorded during Python authoring.
///
/// `output_path` and `wrt_path` name physical SystemIR signals. The compiler
/// resolves proxy ports and expands the output dependency graph only after the
/// complete root system has been assembled. SO3 representations are recorded
/// here so storage dimensions never leak into the public tangent Jacobian.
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
