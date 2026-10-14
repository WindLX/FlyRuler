//! 用户纯函数算子的持久化契约；不持有后端函数或注册表。
use crate::model::{DType, Dimension};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::BTreeMap;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
/// 算子输入或输出的静态形状与逻辑类型。
pub struct TensorSpec {
    pub shape: Vec<usize>,
    pub dtype: DType,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
/// 可序列化静态属性的标量类型。
pub enum AttributeKind {
    Float,
    Int,
    Bool,
    Str,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
/// 静态属性 schema；默认值仅供声明层规范化。
pub struct AttributeSpec {
    pub kind: AttributeKind,
    pub default: Option<Value>,
    pub minimum: Option<f64>,
    pub maximum: Option<f64>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
/// 后端无关的数学语义与端口契约。
pub struct OperatorDefinition {
    pub id: String,
    pub version: String,
    pub inputs: Vec<TensorSpec>,
    pub output: TensorSpec,
    pub attributes: BTreeMap<String, AttributeSpec>,
    pub contract: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
/// 调用保存数学定义和静态属性，不保存后端可执行对象。
pub struct OperatorCall {
    pub definition: OperatorDefinition,
    pub attributes: BTreeMap<String, Value>,
}

impl TensorSpec {
    /// 遵循 FlyRuler 标量规范，将静态 shape 转为 Dimension。
    pub fn dimension(&self) -> Result<Dimension, String> {
        if self.shape.contains(&0) {
            return Err("tensor dimensions must be positive".into());
        }
        Dimension::try_from_vec(&self.shape).map_err(|error| error.to_string())
    }
}

impl OperatorCall {
    /// 校验持久化数学定义、端口和调用属性。
    pub fn validate(&self) -> Result<(), String> {
        let definition = &self.definition;
        if definition.id.trim().is_empty()
            || definition.version.trim().is_empty()
            || definition.contract.trim().is_empty()
        {
            return Err(
                "operator id, semantic version and mathematical contract must not be empty".into(),
            );
        }
        definition.output.dimension()?;
        for input in &definition.inputs {
            input.dimension()?;
        }
        for key in self.attributes.keys() {
            if !definition.attributes.contains_key(key) {
                return Err(format!("unknown static attribute {key}"));
            }
        }
        for (key, spec) in &definition.attributes {
            let value = self
                .attributes
                .get(key)
                .ok_or_else(|| format!("missing static attribute {key}"))?;
            let valid = match spec.kind {
                AttributeKind::Float => value.is_number(),
                AttributeKind::Int => value.is_i64(),
                AttributeKind::Bool => value.is_boolean(),
                AttributeKind::Str => value.is_string(),
            };
            if !valid {
                return Err(format!("attribute {key} does not match {:?}", spec.kind));
            }
            if let Some(number) = value.as_f64()
                && (!number.is_finite()
                    || spec.minimum.is_some_and(|limit| number < limit)
                    || spec.maximum.is_some_and(|limit| number > limit))
            {
                return Err(format!("attribute {key} violates its numeric bounds"));
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize)]
/// 编译后端需求所需的节点路径和导数阶数。
pub struct CallSite {
    pub path: String,
    pub specification: OperatorCall,
    pub derivative_order: usize,
}

/// 在同一表达式作用域消重；包装 signal 和内部 expr 可以共享 expr_id。
pub fn collect_calls(
    node: &super::ExprNode,
    path: &str,
    order: usize,
    seen: &mut std::collections::HashSet<String>,
    result: &mut Vec<CallSite>,
) {
    use super::ExprNode;
    match node {
        ExprNode::Expr {
            call,
            args,
            kwargs,
            expr_id,
            ..
        } => {
            if let Some(id) = expr_id
                && !seen.insert(id.clone())
            {
                return;
            }
            if let Some(call) = call {
                result.push(CallSite {
                    path: path.into(),
                    specification: *call.clone(),
                    derivative_order: order,
                });
            }
            for arg in args.iter().chain(kwargs.values()) {
                collect_calls(arg, path, order, seen, result);
            }
        }
        ExprNode::Signal {
            expr: Some(expr), ..
        } => collect_calls(expr, path, order, seen, result),
        ExprNode::List { items } => {
            for item in items {
                collect_calls(item, path, order, seen, result);
            }
        }
        _ => {}
    }
}

/// 按稳定路径顺序收集系统及子系统的调用身份。
pub fn system_calls(ir: &super::SystemIr) -> Vec<CallSite> {
    let mut result = Vec::new();
    let mut blocks: Vec<_> = ir.blocks.iter().collect();
    blocks.sort_by_key(|(path, _)| *path);
    for (path, block) in blocks {
        let mut seen = std::collections::HashSet::new();
        for expressions in [
            &block.output_exprs,
            &block.dynamics,
            &block.next_step,
            &block.constraints,
            &block.effects,
        ] {
            let mut roots: Vec<_> = expressions.iter().collect();
            roots.sort_by_key(|(name, _)| *name);
            for (name, expr) in roots {
                collect_calls(expr, &format!("{path}::{name}"), 0, &mut seen, &mut result);
            }
        }
    }
    let mut subsystems: Vec<_> = ir.subsystems.iter().collect();
    subsystems.sort_by_key(|(name, _)| *name);
    for (_, subsystem) in subsystems {
        result.extend(system_calls(subsystem));
    }
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn specification() -> OperatorCall {
        serde_json::from_value(json!({
            "definition": {
                "id": "test.scale", "version": "1", "contract": "y = scale * x",
                "inputs": [{"shape": [3], "dtype": "Float"}],
                "output": {"shape": [3], "dtype": "Float"},
                "attributes": {"scale": {"kind": "float", "default": 2.0, "minimum": 0.0, "maximum": 4.0}}
            },
            "attributes": {"scale": 2.0}
        })).unwrap()
    }

    #[test]
    fn call_contract_round_trips_without_executable_objects() {
        let call = specification();
        call.validate().unwrap();
        let bytes = serde_json::to_vec(&call).unwrap();
        assert_eq!(call, serde_json::from_slice(&bytes).unwrap());
        assert_eq!(
            call.definition.output.dimension().unwrap(),
            Dimension::Vector(3)
        );
        assert_eq!(
            TensorSpec {
                shape: vec![1],
                dtype: DType::Float
            }
            .dimension()
            .unwrap(),
            Dimension::Scalar()
        );
    }

    #[test]
    fn call_contract_rejects_missing_unknown_and_invalid_attributes() {
        let mut call = specification();
        call.attributes.clear();
        assert!(call.validate().unwrap_err().contains("missing"));
        call.attributes.insert("scale".into(), json!(5.0));
        assert!(call.validate().unwrap_err().contains("bounds"));
        call.attributes.insert("scale".into(), json!(true));
        assert!(call.validate().unwrap_err().contains("does not match"));
        call.attributes.insert("scale".into(), json!(2.0));
        call.attributes.insert("unknown".into(), json!(2));
        assert!(call.validate().unwrap_err().contains("unknown"));
    }

    #[test]
    fn call_contract_rejects_invalid_tensor_and_empty_identity() {
        let mut call = specification();
        call.definition.output.shape = vec![0];
        assert!(call.validate().is_err());
        call.definition.output.shape = vec![2, 2, 2];
        assert!(call.validate().is_err());
        call.definition.output.shape = vec![];
        call.definition.version.clear();
        assert!(call.validate().is_err());
    }
}
