//! 对递归 [`SystemIr`] 的按路径查询。

use std::collections::{BTreeSet, HashMap};

use crate::model::types::SO3Representation;
use crate::model::{DType, Dimension, Manifold};

use super::{PortDecl, PortIr, SignalKind, SystemIr};

/// SystemIR 中每个物理信号声明共享的元数据。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SignalMetadata {
    pub path: String,
    pub name: String,
    pub kind: SignalKind,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
    pub manifold: Option<Manifold>,
    pub representation: Option<SO3Representation>,
}

impl SignalMetadata {
    fn from_system_port(port: &PortIr, kind: SignalKind) -> Self {
        Self {
            path: port.path.clone(),
            name: port.name.clone(),
            kind,
            dim: port.dim,
            dtype: port.dtype,
            unit: port.unit.clone(),
            description: port.description.clone(),
            manifold: port.manifold,
            representation: port
                .manifold
                .filter(|manifold| *manifold == Manifold::SO3)
                .and_then(|manifold| manifold.try_get_so3_representation(port.dim).ok()),
        }
    }

    fn from_block_port(port: &PortDecl, kind: SignalKind) -> Self {
        Self {
            path: port.path.clone(),
            name: port.name.clone(),
            kind,
            dim: port.dim,
            dtype: port.dtype,
            unit: port.unit.clone(),
            description: port.description.clone(),
            manifold: port.manifold,
            representation: port
                .manifold
                .filter(|manifold| *manifold == Manifold::SO3)
                .and_then(|manifold| manifold.try_get_so3_representation(port.dim).ok()),
        }
    }
}

/// SystemIR 树中每个物理信号的递归、按路径索引视图。
#[derive(Debug, Clone, Default)]
pub struct IrSignalIndex {
    entries: HashMap<String, SignalMetadata>,
    duplicate_paths: BTreeSet<String>,
}

impl IrSignalIndex {
    /// 按路径获取信号元数据。
    pub fn get(&self, path: &str) -> Option<&SignalMetadata> {
        self.entries.get(path)
    }

    /// 判断索引中是否存在该路径。
    pub fn contains(&self, path: &str) -> bool {
        self.entries.contains_key(path)
    }

    /// 遍历所有已存储的路径。
    pub fn paths(&self) -> impl Iterator<Item = &str> {
        self.entries.keys().map(String::as_str)
    }

    /// 遍历所有重复出现的路径。
    pub fn duplicate_paths(&self) -> impl Iterator<Item = &str> {
        self.duplicate_paths.iter().map(String::as_str)
    }

    /// 判断该路径是否重复出现。
    pub fn is_duplicate(&self, path: &str) -> bool {
        self.duplicate_paths.contains(path)
    }

    fn insert(&mut self, metadata: SignalMetadata) {
        if self.entries.contains_key(&metadata.path) {
            self.duplicate_paths.insert(metadata.path);
        } else {
            self.entries.insert(metadata.path.clone(), metadata);
        }
    }
}

impl SystemIr {
    /// 以绝对信号路径为唯一键构建递归索引。
    pub fn signal_index(&self) -> IrSignalIndex {
        let mut index = IrSignalIndex::default();
        collect_signals(self, &mut index);
        index
    }
}

fn collect_signals(ir: &SystemIr, index: &mut IrSignalIndex) {
    for port in &ir.system_inputs {
        index.insert(SignalMetadata::from_system_port(
            port,
            SignalKind::SystemInput,
        ));
    }
    for port in &ir.system_outputs {
        index.insert(SignalMetadata::from_system_port(
            port,
            SignalKind::SystemOutput,
        ));
    }
    for block in ir.blocks.values() {
        for port in block.inputs.values() {
            index.insert(SignalMetadata::from_block_port(port, SignalKind::Input));
        }
        for port in block.outputs.values() {
            index.insert(SignalMetadata::from_block_port(port, SignalKind::Output));
        }
        for port in block.states.values() {
            index.insert(SignalMetadata::from_block_port(port, SignalKind::State));
        }
        for port in block.discrete_states.values() {
            index.insert(SignalMetadata::from_block_port(
                port,
                SignalKind::DiscreteState,
            ));
        }
        for port in block.params.values() {
            index.insert(SignalMetadata::from_block_port(port, SignalKind::Param));
        }
    }
    for subsystem in ir.subsystems.values() {
        collect_signals(subsystem, index);
    }
}

#[cfg(test)]
mod tests {
    use serde_json::Value;

    use super::*;
    use crate::ir::{BlockIr, ConnectionIr, ResourceIr};

    fn port(name: &str, path: &str, kind: SignalKind, dim: Dimension) -> PortDecl {
        PortDecl {
            name: name.to_string(),
            path: path.to_string(),
            dim,
            dtype: DType::Float,
            description: format!("{name} description"),
            unit: "m/s".to_string(),
            kind,
            manifold: (kind == SignalKind::State).then_some(Manifold::SO3),
            default_value: None,
        }
    }

    fn system_port(name: &str, path: &str, dim: Dimension) -> PortIr {
        PortIr {
            name: name.to_string(),
            path: path.to_string(),
            dim,
            dtype: DType::Float,
            description: String::new(),
            unit: String::new(),
            expr: None,
            expr_id: None,
            signal_kind: Some(SignalKind::SystemInput),
            default_value: None,
            manifold: Some(Manifold::Euclidean),
        }
    }

    fn empty_system(name: &str) -> SystemIr {
        SystemIr {
            schema_: "fly-ruler.system-ir".to_string(),
            name: name.to_string(),
            description: String::new(),
            blocks: HashMap::new(),
            subsystems: HashMap::new(),
            connections: Vec::<ConnectionIr>::new(),
            system_inputs: Vec::new(),
            system_outputs: Vec::new(),
            resources: HashMap::<String, ResourceIr>::new(),
            effect_catalog: None,
        }
    }

    #[test]
    fn indexes_all_block_kinds_and_nested_system_ports() {
        let mut root = empty_system("Root");
        root.system_inputs
            .push(system_port("u", "Root::u", Dimension::Vector(3)));

        let mut block = BlockIr {
            name: "body".to_string(),
            description: String::new(),
            type_id: "Body".to_string(),
            config: Value::Null,
            inputs: HashMap::new(),
            states: HashMap::new(),
            discrete_states: HashMap::new(),
            params: HashMap::new(),
            outputs: HashMap::new(),
            output_exprs: HashMap::new(),
            dynamics: HashMap::new(),
            next_step: HashMap::new(),
            next_step_sample_at: HashMap::new(),
            constraints: HashMap::new(),
            effects: HashMap::new(),
            effect_output_paths: HashMap::new(),
            effect_metadata: HashMap::new(),
            jacobian: None,
        };
        block.inputs.insert(
            "u".to_string(),
            port("u", "Root.body::u", SignalKind::Input, Dimension::Vector(3)),
        );
        block.states.insert(
            "rotation".to_string(),
            port(
                "rotation",
                "Root.body::rotation",
                SignalKind::State,
                Dimension::Matrix(3, 3),
            ),
        );
        block.discrete_states.insert(
            "mode".to_string(),
            port(
                "mode",
                "Root.body::mode",
                SignalKind::DiscreteState,
                Dimension::Scalar(),
            ),
        );
        block.params.insert(
            "gain".to_string(),
            port(
                "gain",
                "Root.body::gain",
                SignalKind::Param,
                Dimension::Scalar(),
            ),
        );
        block.outputs.insert(
            "y".to_string(),
            port(
                "y",
                "Root.body::y",
                SignalKind::Output,
                Dimension::Vector(3),
            ),
        );
        root.blocks.insert("Root.body".to_string(), block);

        let mut child = empty_system("child");
        child.system_outputs.push(system_port(
            "result",
            "Root.child::result",
            Dimension::Matrix(2, 3),
        ));
        let mut grandchild = empty_system("grandchild");
        grandchild.system_inputs.push(system_port(
            "command",
            "Root.child.grandchild::command",
            Dimension::Vector(2),
        ));
        child
            .subsystems
            .insert("grandchild".to_string(), grandchild);
        root.subsystems.insert("child".to_string(), child);

        let index = root.signal_index();
        assert_eq!(index.paths().count(), 8);
        assert_eq!(index.get("Root.body::u").unwrap().kind, SignalKind::Input);
        assert_eq!(
            index.get("Root.body::rotation").unwrap().manifold,
            Some(Manifold::SO3)
        );
        assert_eq!(
            index.get("Root.body::rotation").unwrap().representation,
            Some(SO3Representation::RotationMatrix)
        );
        assert_eq!(
            index.get("Root.child::result").unwrap().kind,
            SignalKind::SystemOutput
        );
        assert!(index.contains("Root.child.grandchild::command"));
        assert!(!index.contains("Root::missing"));
    }

    #[test]
    fn reports_duplicate_absolute_paths() {
        let mut root = empty_system("Root");
        root.system_inputs
            .push(system_port("u", "Root::shared", Dimension::Scalar()));
        root.system_outputs
            .push(system_port("y", "Root::shared", Dimension::Scalar()));

        let index = root.signal_index();
        assert!(index.is_duplicate("Root::shared"));
        assert_eq!(
            index.duplicate_paths().collect::<Vec<_>>(),
            ["Root::shared"]
        );
    }
}
