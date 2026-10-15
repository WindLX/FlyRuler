//! 表达式 DAG 的紧凑持久化与共享加载。
//!
//! 每个根使用局部拓扑节点表；引用编号由结构遍历产生，不写入内存地址。
//! 内存地址只在一次遍历期间消重，加载后用 Arc 恢复表达式体的共享关系。

use std::collections::{BTreeMap, HashMap, HashSet};
use std::sync::Arc;

use serde::{Deserialize, Deserializer, Serialize, Serializer};

use super::expr::{ExprNode, IndexItem};
use super::kind::{ResourceKind, SignalKind};
use super::serde_helpers::{
    deserialize_dim, deserialize_dim_opt, deserialize_dtype, deserialize_dtype_opt, serialize_dim,
    serialize_dim_opt, serialize_dtype, serialize_dtype_opt,
};
use crate::model::{DType, Dimension};

const EXPRESSION_DAG_VERSION: u32 = 1;

/// 子节点参数为 usize 时写入表内引用，为 ExprNode 时读取既有树形声明。
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(tag = "kind", bound(deserialize = "T: Deserialize<'de>"))]
enum SerializedNode<T> {
    #[serde(rename = "list")]
    List {
        #[serde(default)]
        items: Vec<T>,
    },
    #[serde(rename = "index")]
    Index {
        #[serde(default)]
        items: Vec<IndexItem>,
    },
    #[serde(rename = "expr")]
    Expr {
        /// 通用用户调用的数学定义和静态属性，普通算子不携带此字段。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        call: Option<Box<super::call::OperatorCall>>,
        op: String,
        #[serde(default)]
        args: Vec<T>,
        #[serde(default)]
        kwargs: BTreeMap<String, T>,
        #[serde(default)]
        #[serde(
            serialize_with = "serialize_dim_opt",
            deserialize_with = "deserialize_dim_opt"
        )]
        shape: Option<Dimension>,
        #[serde(default)]
        #[serde(
            serialize_with = "serialize_dtype_opt",
            deserialize_with = "deserialize_dtype_opt"
        )]
        dtype: Option<DType>,
        #[serde(default)]
        expr_id: Option<String>,
    },
    #[serde(rename = "signal")]
    Signal {
        name: String,
        path: String,
        signal_kind: SignalKind,
        #[serde(serialize_with = "serialize_dim", deserialize_with = "deserialize_dim")]
        dim: Dimension,
        #[serde(
            serialize_with = "serialize_dtype",
            deserialize_with = "deserialize_dtype"
        )]
        dtype: DType,
        #[serde(default)]
        unit: String,
        #[serde(default)]
        description: String,
        #[serde(default)]
        expr: Option<T>,
        #[serde(default)]
        expr_id: Option<String>,
    },
    #[serde(rename = "literal")]
    Literal {
        #[serde(
            serialize_with = "serialize_dtype",
            deserialize_with = "deserialize_dtype"
        )]
        dtype: DType,
        #[serde(serialize_with = "serialize_dim", deserialize_with = "deserialize_dim")]
        shape: Dimension,
        value: serde_json::Value,
    },
    #[serde(rename = "resource")]
    Resource {
        path: String,
        name: String,
        resource_kind: ResourceKind,
        #[serde(default)]
        #[serde(
            serialize_with = "serialize_dim_opt",
            deserialize_with = "deserialize_dim_opt"
        )]
        output_dim: Option<Dimension>,
    },
}

impl ExprNode {
    /// 只转换一层子节点，静态属性和数值载荷保持原编码。
    fn map_children<'a, T>(
        &'a self,
        mut child: impl FnMut(&'a ExprNode) -> T,
    ) -> SerializedNode<T> {
        match self {
            ExprNode::List { items } => SerializedNode::List {
                items: items.iter().map(&mut child).collect(),
            },
            ExprNode::Index { items } => SerializedNode::Index {
                items: items.clone(),
            },
            ExprNode::Expr {
                call,
                op,
                args,
                kwargs,
                shape,
                dtype,
                expr_id,
            } => SerializedNode::Expr {
                call: call.clone(),
                op: op.clone(),
                args: args.iter().map(&mut child).collect(),
                kwargs: {
                    let mut keys: Vec<_> = kwargs.keys().collect();
                    keys.sort();
                    keys.into_iter()
                        .map(|k| (k.clone(), child(&kwargs[k])))
                        .collect()
                },
                shape: *shape,
                dtype: *dtype,
                expr_id: expr_id.clone(),
            },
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
            } => SerializedNode::Signal {
                name: name.clone(),
                path: path.clone(),
                signal_kind: *signal_kind,
                dim: *dim,
                dtype: *dtype,
                unit: unit.clone(),
                description: description.clone(),
                expr: expr.as_deref().map(&mut child),
                expr_id: expr_id.clone(),
            },
            ExprNode::Literal {
                dtype,
                shape,
                value,
            } => SerializedNode::Literal {
                dtype: *dtype,
                shape: *shape,
                value: value.clone(),
            },
            ExprNode::Resource {
                path,
                name,
                resource_kind,
                output_dim,
            } => SerializedNode::Resource {
                path: path.clone(),
                name: name.clone(),
                resource_kind: *resource_kind,
                output_dim: *output_dim,
            },
        }
    }

    /// 每个存储节点访问一次；共享表达式体按地址消重，小型信号包装分别计数。
    pub fn walk(&self) -> impl Iterator<Item = &ExprNode> {
        let mut pending = vec![self];
        let mut seen = HashSet::new();
        std::iter::from_fn(move || {
            while let Some(node) = pending.pop() {
                if !seen.insert(node as *const ExprNode) {
                    continue;
                }
                match node {
                    ExprNode::Signal {
                        expr: Some(inner), ..
                    } => pending.push(inner),
                    ExprNode::Expr { args, kwargs, .. } => {
                        let mut keys: Vec<_> = kwargs.keys().collect();
                        keys.sort();
                        pending.extend(keys.into_iter().rev().map(|k| &kwargs[k]));
                        pending.extend(args.iter().rev());
                    }
                    ExprNode::List { items } => pending.extend(items.iter().rev()),
                    _ => {}
                }
                return Some(node);
            }
            None
        })
    }
}

#[derive(Serialize, Deserialize)]
/// 单根表达式的持久化文档，节点引用只能指向表中更早的记录。
struct ExpressionDocument {
    kind: String,
    version: u32,
    root: usize,
    nodes: Vec<SerializedNode<usize>>,
}

impl Serialize for ExprNode {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut ids = HashMap::new();
        let mut nodes = Vec::new();
        let mut pending = vec![(self, false)];
        while let Some((node, ready)) = pending.pop() {
            let address = node as *const ExprNode;
            if ids.contains_key(&address) {
                continue;
            }
            if !ready {
                // 先登记后序任务，所有子节点完成后才分配父节点编号。
                pending.push((node, true));
                node.map_children(|child| pending.push((child, false)));
                continue;
            }
            let entry = node.map_children(|child| ids[&(child as *const ExprNode)]);
            ids.insert(address, nodes.len());
            nodes.push(entry);
        }
        ExpressionDocument {
            kind: "dag".into(),
            version: EXPRESSION_DAG_VERSION,
            root: ids[&(self as *const ExprNode)],
            nodes,
        }
        .serialize(serializer)
    }
}

/// 将一条编码记录还原为节点；由调用方解析子节点引用。
fn restore_node<T, E>(
    node: SerializedNode<T>,
    mut child: impl FnMut(T) -> Result<Arc<ExprNode>, E>,
) -> Result<ExprNode, E> {
    Ok(match node {
        SerializedNode::List { items } => ExprNode::List {
            items: items
                .into_iter()
                .map(|n| child(n).map(|n| (*n).clone()))
                .collect::<Result<_, _>>()?,
        },
        SerializedNode::Index { items } => ExprNode::Index { items },
        SerializedNode::Expr {
            call,
            op,
            args,
            kwargs,
            shape,
            dtype,
            expr_id,
        } => ExprNode::Expr {
            call,
            op,
            args: args
                .into_iter()
                .map(|n| child(n).map(|n| (*n).clone()))
                .collect::<Result<_, _>>()?,
            kwargs: kwargs
                .into_iter()
                .map(|(k, v)| child(v).map(|n| (k, (*n).clone())))
                .collect::<Result<_, _>>()?,
            shape,
            dtype,
            expr_id,
        },
        SerializedNode::Signal {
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
            name,
            path,
            signal_kind,
            dim,
            dtype,
            unit,
            description,
            // 直接保留节点池中的 Arc，不重新分配共享表达式体。
            expr: expr.map(&mut child).transpose()?,
            expr_id,
        },
        SerializedNode::Literal {
            dtype,
            shape,
            value,
        } => ExprNode::Literal {
            dtype,
            shape,
            value,
        },
        SerializedNode::Resource {
            path,
            name,
            resource_kind,
            output_dim,
        } => ExprNode::Resource {
            path,
            name,
            resource_kind,
            output_dim,
        },
    })
}

impl<'de> Deserialize<'de> for ExprNode {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let value = serde_json::Value::deserialize(deserializer)?;
        if value.get("kind").and_then(|v| v.as_str()) == Some("dag") {
            let document: ExpressionDocument =
                serde_json::from_value(value).map_err(serde::de::Error::custom)?;
            if document.version != EXPRESSION_DAG_VERSION || document.kind != "dag" {
                return Err(serde::de::Error::custom(
                    "unsupported expression DAG version",
                ));
            }
            let mut nodes: Vec<Arc<ExprNode>> = Vec::with_capacity(document.nodes.len());
            for entry in document.nodes {
                let node = restore_node(entry, |id| {
                    nodes.get(id).cloned().ok_or_else(|| {
                        serde::de::Error::custom(
                            "expression DAG reference must name an earlier node",
                        )
                    })
                })?;
                nodes.push(Arc::new(node));
            }
            nodes
                .get(document.root)
                .map(|n| (**n).clone())
                .ok_or_else(|| serde::de::Error::custom("invalid expression DAG root"))
        } else {
            // 旧声明可以读取；后续规范化导出统一使用 DAG 文档。
            let node: SerializedNode<ExprNode> =
                serde_json::from_value(value).map_err(serde::de::Error::custom)?;
            restore_node(node, |n| Ok(Arc::new(n)))
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn leaf() -> ExprNode {
        ExprNode::Literal {
            dtype: DType::Float,
            shape: Dimension::Scalar(),
            value: json!(0.2),
        }
    }

    fn wrap(expr: Arc<ExprNode>) -> ExprNode {
        ExprNode::Signal {
            name: "value".into(),
            path: String::new(),
            signal_kind: SignalKind::Expr,
            dim: Dimension::Scalar(),
            dtype: DType::Float,
            unit: String::new(),
            description: String::new(),
            expr: Some(expr),
            expr_id: None,
        }
    }

    #[test]
    fn encoding_and_restoration_preserve_shared_allocations() {
        let mut node = leaf();
        for _ in 0..64 {
            let inner = Arc::new(node);
            node = ExprNode::Expr {
                call: None,
                op: "add".into(),
                args: vec![wrap(inner.clone()), wrap(inner)],
                kwargs: HashMap::new(),
                shape: Some(Dimension::Scalar()),
                dtype: Some(DType::Float),
                expr_id: None,
            };
        }
        let value = serde_json::to_value(&node).unwrap();
        assert_eq!(value["nodes"].as_array().unwrap().len(), 193);
        let restored: ExprNode = serde_json::from_value(value).unwrap();
        let ExprNode::Expr { args, .. } = &restored else {
            panic!("expected expr")
        };
        let (ExprNode::Signal { expr: Some(a), .. }, ExprNode::Signal { expr: Some(b), .. }) =
            (&args[0], &args[1])
        else {
            panic!("expected wrappers")
        };
        assert!(Arc::ptr_eq(a, b));
        assert_eq!(restored.walk().count(), 193);
    }

    #[test]
    fn graph_rejects_forward_references_cycles_roots_and_versions() {
        for value in [
            json!({
                "kind": "dag", "version": 1, "root": 0,
                "nodes": [{"kind": "list", "items": [0]}]
            }),
            json!({
                "kind": "dag", "version": 1, "root": 1,
                "nodes": [{"kind": "list", "items": []}]
            }),
            json!({"kind": "dag", "version": 2, "root": 0, "nodes": []}),
        ] {
            assert!(serde_json::from_value::<ExprNode>(value).is_err());
        }
    }

    #[test]
    fn keyword_order_does_not_change_reference_numbering() {
        let make = |keys: &[&str]| ExprNode::Expr {
            call: None,
            op: "example".into(),
            args: vec![],
            kwargs: keys.iter().map(|key| (key.to_string(), leaf())).collect(),
            shape: None,
            dtype: None,
            expr_id: None,
        };
        assert_eq!(
            serde_json::to_value(make(&["b", "a"])).unwrap(),
            serde_json::to_value(make(&["a", "b"])).unwrap()
        );
    }
}
