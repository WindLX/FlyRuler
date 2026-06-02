//! Semantic IR — deserialized from Python SystemSchema JSON.
//!
//! Strong-typed Rust mirrors of the Python IR data structures.
//! Uses model enums (`DType`, `Dimension`, `Manifold`) and semantic
//! enums (`SignalKind`, `ResourceKind`) via custom serde deserializers.

use std::collections::HashMap;

use serde::de;
use serde::{Deserialize, Deserializer, Serialize};

use crate::model::{DType, Dimension, Manifold};
use crate::semantic::kind::{ResourceKind, SignalKind};

// ---------------------------------------------------------------------------
// Custom serde helpers — deserialize JSON strings/arrays into model enums
// ---------------------------------------------------------------------------

fn deserialize_dim<'de, D>(d: D) -> Result<Dimension, D::Error>
where
    D: Deserializer<'de>,
{
    let v: Vec<usize> = Vec::<usize>::deserialize(d)?;
    Dimension::from_vec(&v).map_err(de::Error::custom)
}

fn deserialize_dim_opt<'de, D>(d: D) -> Result<Option<Dimension>, D::Error>
where
    D: Deserializer<'de>,
{
    #[derive(Deserialize)]
    struct Wrapper(#[serde(deserialize_with = "deserialize_dim")] Dimension);
    Option::<Wrapper>::deserialize(d).map(|w| w.map(|w| w.0))
}

fn deserialize_dtype<'de, D>(d: D) -> Result<DType, D::Error>
where
    D: Deserializer<'de>,
{
    let s: String = String::deserialize(d)?;
    Ok(DType::from(s.as_str()))
}

fn deserialize_dtype_opt<'de, D>(d: D) -> Result<Option<DType>, D::Error>
where
    D: Deserializer<'de>,
{
    #[derive(Deserialize)]
    struct Wrapper(#[serde(deserialize_with = "deserialize_dtype")] DType);
    Option::<Wrapper>::deserialize(d).map(|w| w.map(|w| w.0))
}

fn deserialize_manifold_opt<'de, D>(d: D) -> Result<Option<Manifold>, D::Error>
where
    D: Deserializer<'de>,
{
    let s: Option<String> = Option::<String>::deserialize(d)?;
    Ok(s.map(|ref s| Manifold::from(s.as_str())))
}

fn deserialize_signal_kind_opt<'de, D>(d: D) -> Result<Option<SignalKind>, D::Error>
where
    D: Deserializer<'de>,
{
    Option::<SignalKind>::deserialize(d)
}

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
    pub connections: Vec<ConnectionIr>,
    #[serde(default)]
    pub system_inputs: Vec<PortIr>,
    #[serde(default)]
    pub system_outputs: Vec<PortIr>,
    #[serde(default)]
    pub resources: HashMap<String, ResourceIr>,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct BlockIr {
    pub key: String,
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
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct ConnectionIr {
    pub src: String,
    pub dst: String,
}

// ---------------------------------------------------------------------------
// PortDecl — semantic declaration of a physical signal.
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PortDecl {
    pub name: String,
    pub path: String,
    #[serde(deserialize_with = "deserialize_dim")]
    pub dim: Dimension,
    #[serde(deserialize_with = "deserialize_dtype")]
    pub dtype: DType,
    #[serde(default)]
    pub description: String,
    #[serde(default)]
    pub unit: String,
    pub kind: SignalKind,
    #[serde(default)]
    #[serde(deserialize_with = "deserialize_manifold_opt")]
    pub manifold: Option<Manifold>,
    #[serde(default)]
    pub default_value: Option<serde_json::Value>,
}

impl From<&PortDecl> for PortIr {
    fn from(port: &PortDecl) -> Self {
        Self {
            name: port.name.clone(),
            path: port.path.clone(),
            dim: port.dim,
            dtype: port.dtype,
            description: port.description.clone(),
            unit: port.unit.clone(),
            expr: None,
            expr_id: None,
            signal_kind: Some(port.kind),
            default_value: port.default_value.clone(),
            manifold: port.manifold,
        }
    }
}

// ---------------------------------------------------------------------------
// PortIr — strong-typed with custom deserializers
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PortIr {
    pub name: String,
    pub path: String,
    #[serde(deserialize_with = "deserialize_dim")]
    pub dim: Dimension,
    #[serde(deserialize_with = "deserialize_dtype")]
    pub dtype: DType,
    #[serde(default)]
    pub description: String,
    #[serde(default)]
    pub unit: String,
    #[serde(default)]
    pub expr: Option<ExprNode>,
    #[serde(default)]
    pub expr_id: Option<String>,
    #[serde(default)]
    #[serde(deserialize_with = "deserialize_signal_kind_opt")]
    pub signal_kind: Option<SignalKind>,
    #[serde(default)]
    pub default_value: Option<serde_json::Value>,
    #[serde(default)]
    #[serde(deserialize_with = "deserialize_manifold_opt")]
    pub manifold: Option<Manifold>,
}

impl PortIr {
    /// Return `true` if this port is a block input (kind = `Input`).
    pub fn is_input(&self) -> bool {
        self.signal_kind == Some(SignalKind::Input)
    }

    /// Return `true` if this port is a system input (kind = `SystemInput`).
    pub fn is_system_input(&self) -> bool {
        self.signal_kind == Some(SignalKind::SystemInput)
    }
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
    #[serde(deserialize_with = "deserialize_dim_vec")]
    pub input_dims: Vec<Dimension>,
    #[serde(default)]
    #[serde(deserialize_with = "deserialize_dim_opt")]
    pub output_dim: Option<Dimension>,
    #[serde(default)]
    #[serde(deserialize_with = "deserialize_dim_opt")]
    pub value_shape: Option<Dimension>,
    #[serde(default)]
    #[serde(deserialize_with = "deserialize_dim_opt")]
    pub grid_shape: Option<Dimension>,
    #[serde(default)]
    pub method: Option<String>,
}

fn deserialize_dim_vec<'de, D>(d: D) -> Result<Vec<Dimension>, D::Error>
where
    D: Deserializer<'de>,
{
    let shapes: Vec<Vec<usize>> = Vec::<Vec<usize>>::deserialize(d)?;
    shapes
        .into_iter()
        .map(|v| Dimension::from_vec(&v).map_err(de::Error::custom))
        .collect()
}

// ---------------------------------------------------------------------------
// ExprNode — recursive expression tree with strong types
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(tag = "kind")]
pub enum ExprNode {
    #[serde(rename = "list")]
    List {
        #[serde(default)]
        items: Vec<ExprNode>,
    },
    #[serde(rename = "expr")]
    Expr {
        op: String,
        #[serde(default)]
        args: Vec<ExprNode>,
        #[serde(default)]
        kwargs: HashMap<String, ExprNode>,
        #[serde(default)]
        #[serde(deserialize_with = "deserialize_dim_opt")]
        shape: Option<Dimension>,
        #[serde(default)]
        #[serde(deserialize_with = "deserialize_dtype_opt")]
        dtype: Option<DType>,
        #[serde(default)]
        expr_id: Option<String>,
    },
    #[serde(rename = "signal")]
    Signal {
        name: String,
        path: String,
        signal_kind: SignalKind,
        #[serde(deserialize_with = "deserialize_dim")]
        dim: Dimension,
        #[serde(deserialize_with = "deserialize_dtype")]
        dtype: DType,
        #[serde(default)]
        unit: String,
        #[serde(default)]
        description: String,
        #[serde(default)]
        expr: Option<Box<ExprNode>>,
        #[serde(default)]
        expr_id: Option<String>,
    },
    #[serde(rename = "literal")]
    Literal {
        #[serde(deserialize_with = "deserialize_dtype")]
        dtype: DType,
        #[serde(deserialize_with = "deserialize_dim")]
        shape: Dimension,
        value: serde_json::Value,
    },
    #[serde(rename = "resource")]
    Resource {
        path: String,
        name: String,
        resource_kind: ResourceKind,
        data: serde_json::Value,
    },
}

impl ExprNode {
    pub fn is_expr(&self) -> bool {
        matches!(self, ExprNode::Expr { .. })
    }

    pub fn is_signal(&self) -> bool {
        matches!(self, ExprNode::Signal { .. })
    }

    pub fn is_literal(&self) -> bool {
        matches!(self, ExprNode::Literal { .. })
    }

    pub fn op(&self) -> Option<&str> {
        match self {
            ExprNode::Expr { op, .. } => Some(op.as_str()),
            _ => None,
        }
    }

    pub fn args(&self) -> Option<&[ExprNode]> {
        match self {
            ExprNode::Expr { args, .. } => Some(args.as_slice()),
            _ => None,
        }
    }

    pub fn signal_kind(&self) -> Option<SignalKind> {
        match self {
            ExprNode::Signal { signal_kind, .. } => Some(*signal_kind),
            _ => None,
        }
    }

    pub fn signal_path(&self) -> Option<&str> {
        match self {
            ExprNode::Signal { path, .. } => Some(path.as_str()),
            _ => None,
        }
    }
}

#[cfg(test)]
mod tests {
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
              "key": "b1",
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
