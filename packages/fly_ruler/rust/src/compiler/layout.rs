use serde::{Deserialize, Serialize};
use std::collections::HashMap;

use crate::error::FlyRulerResult;
use crate::ids::PortId;
use crate::model::Topology;
use crate::model::entity::PortKind;
use crate::model::types::{Dimension, Manifold, SO3Representation};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ManifoldSegment {
    pub(crate) port_id: PortId,
    pub(crate) manifold: Manifold,
    pub(crate) representation: Option<SO3Representation>,
    pub(crate) storage_start: usize,
    pub(crate) storage_end: usize,
    pub(crate) tangent_start: usize,
    pub(crate) tangent_end: usize,
    pub(crate) storage_shape: Vec<usize>,
}

/// 将端口 ID 映射到扁平信号向量中的索引。
///
/// 用于管理状态向量、输入向量、输出向量等的布局，
/// 以便高效计算。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct SignalMapping {
    /// 从端口 ID 到 (起始索引, 维度) 的映射
    port_layout: HashMap<PortId, (usize, Dimension)>,
    /// 扁平向量的总大小
    total_size: usize,
}

impl SignalMapping {
    pub(crate) fn from_ports_iter(ports: impl Iterator<Item = (PortId, Dimension)>) -> Self {
        let (port_layout, offset) = ports.fold(
            (HashMap::new(), 0),
            |(mut layout, mut offset), (port_id, dim)| {
                let size = dim.num_elements();
                layout.insert(port_id, (offset, dim));
                offset += size;
                (layout, offset)
            },
        );

        Self {
            port_layout,
            total_size: offset,
        }
    }

    /// 由端口及其维度列表构建信号映射。
    pub(crate) fn from_ports(ports: &[(PortId, Dimension)]) -> Self {
        Self::from_ports_iter(ports.iter().cloned())
    }

    /// 获取端口的 (起始索引, 形状)。
    pub(crate) fn get_layout(&self, port: PortId) -> Option<(usize, Dimension)> {
        self.port_layout
            .get(&port)
            .map(|(start, dim)| (*start, *dim))
    }

    /// 扁平向量的总大小。
    pub(crate) fn total_size(&self) -> usize {
        self.total_size
    }

    /// 遍历全部 (port_id, 起始索引, 维度) 元组。
    pub(crate) fn iter(&self) -> impl Iterator<Item = (PortId, usize, Dimension)> {
        self.port_layout
            .iter()
            .map(|(&k, &(start, dim))| (k, start, dim))
    }
}

/// 将端口 ID 映射到其流形信息。
///
/// 用于跟踪每个状态端口的流形类型（Euclidean、SO3 等），
/// 这对正确的状态积分与数值计算至关重要。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct ManifoldMapping {
    /// 从端口 ID 到流形类型的映射
    port_manifolds: HashMap<PortId, Manifold>,
}

impl ManifoldMapping {
    /// 由端口及其流形列表构建流形映射。
    pub(crate) fn from_ports(ports: &[(PortId, Manifold)]) -> Self {
        let port_manifolds = ports.iter().copied().collect();
        Self { port_manifolds }
    }

    /// 遍历全部 (port_id, manifold) 元组。
    pub(crate) fn iter(&self) -> impl Iterator<Item = (PortId, Manifold)> + '_ {
        self.port_manifolds.iter().map(|(&k, &v)| (k, v))
    }
}

/// 将字符串键（效应名）映射到扁平信号向量中的索引。
///
/// 用于编译追踪阶段发现的动态效应信号。与使用 PortId 的
/// SignalMapping 不同，这里使用形如 "block_name.effect_name" 的字符串路径。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct EffectLayout {
    /// 从效应路径到 (起始索引, 维度) 的映射
    effect_layout: HashMap<String, (usize, Dimension)>,
    /// 效应路径的有序列表（保持插入顺序）
    ordered_paths: Vec<String>,
    #[serde(default)]
    metadata: HashMap<String, crate::ir::system::EffectMetadata>,
    /// 扁平向量的总大小
    total_size: usize,
}

impl EffectLayout {
    /// 创建一个空的效果布局。
    pub(crate) fn new() -> Self {
        Self::default()
    }

    /// 以给定路径与大小添加一个效果条目。
    /// 返回所添加效果的起始索引。
    pub(crate) fn add(&mut self, path: impl Into<String>, dim: Dimension) -> usize {
        let path = path.into();
        let start = self.total_size;
        self.effect_layout.insert(path.clone(), (start, dim));
        self.ordered_paths.push(path);
        self.total_size += dim.num_elements();
        start
    }

    /// 将语义元数据关联到已经分配槽位的公开诊断路径。
    pub(crate) fn set_metadata(
        &mut self,
        path: String,
        metadata: crate::ir::system::EffectMetadata,
    ) {
        self.metadata.insert(path, metadata);
    }

    /// 查询公开诊断的元数据；旧计划没有声明元数据时为空。
    pub(crate) fn metadata(&self, path: &str) -> Option<&crate::ir::system::EffectMetadata> {
        self.metadata.get(path)
    }

    /// 获取效应路径的 (起始索引, 维度)。
    pub(crate) fn get_layout(&self, path: &str) -> Option<(usize, Dimension)> {
        self.effect_layout.get(path).copied()
    }

    /// 获取效应路径的起始索引。
    pub(crate) fn get_start(&self, path: &str) -> Option<usize> {
        self.effect_layout.get(path).map(|(start, _)| *start)
    }

    /// 获取效应路径的大小。
    pub(crate) fn get_size(&self, path: &str) -> Option<usize> {
        self.effect_layout
            .get(path)
            .map(|(_, dim)| dim.num_elements())
    }

    /// 检查效应路径是否存在。
    pub(crate) fn contains(&self, path: &str) -> bool {
        self.effect_layout.contains_key(path)
    }

    /// 扁平向量的总大小。
    pub(crate) fn total_size(&self) -> usize {
        self.total_size
    }

    /// 效应数量。
    pub(crate) fn len(&self) -> usize {
        self.effect_layout.len()
    }

    /// 按插入顺序遍历全部 (路径, 起始索引, 形状) 元组。
    pub(crate) fn iter(&self) -> impl Iterator<Item = (&str, usize, Dimension)> {
        self.ordered_paths.iter().map(|path| {
            let (start, dim) = self.effect_layout[path];
            (path.as_str(), start, dim)
        })
    }

    /// 获取有序路径列表。
    pub(crate) fn paths(&self) -> &[String] {
        &self.ordered_paths
    }
}

/// 已编译模型的维度。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct ModelDimensions {
    /// 连续状态数量 (x)
    pub(crate) n_continuous_states: usize,
    /// 离散状态数量 (z)
    pub(crate) n_discrete_states: usize,
    /// 参数数量 (p)
    pub(crate) n_parameters: usize,
    /// 输入数量 (u)
    pub(crate) n_inputs: usize,
    /// 输出数量 (y)
    pub(crate) n_outputs: usize,
}

/// 管理已编译模型中各类信号向量的布局。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct VectorLayout {
    /// 连续状态向量布局: x
    pub(crate) continuous_states: SignalMapping,
    /// 连续切向/速度向量布局: xdot
    pub(crate) continuous_tangents: SignalMapping,
    /// 离散状态向量布局: z
    pub(crate) discrete_states: SignalMapping,
    /// 参数向量布局: p
    pub(crate) parameters: SignalMapping,
    /// 输入向量布局: u
    pub(crate) inputs: SignalMapping,
    /// 输出向量布局: y
    pub(crate) outputs: SignalMapping,
    /// 连续状态的流形信息
    pub(crate) continuous_manifolds: ManifoldMapping,
}

impl VectorLayout {
    /// 由拓扑构建向量布局。
    pub(crate) fn from_topology(topo: &Topology) -> FlyRulerResult<Self> {
        let sorted_block_ids = topo.sorted_block_ids();

        let mut continuous_states_ports = Vec::new();
        let mut continuous_tangent_ports = Vec::new();
        let mut discrete_states_ports = Vec::new();
        let mut parameter_ports = Vec::new();
        let mut continuous_manifolds_data = Vec::new();

        // Collect ports from all blocks
        for block_id in sorted_block_ids {
            let block = topo.get_block_data(block_id)?;

            // Collect continuous states, discrete states, and parameters using iterators
            for &port_id in block.iter_continuous_states() {
                let port = topo.get_port_data(port_id)?;
                let storage_dim = port.dim();
                let manifold = if let PortKind::State(spec) = port.kind() {
                    spec.manifold()
                } else {
                    Manifold::Euclidean
                };
                let tangent_dim = manifold.try_get_tangent_dim(storage_dim)?;
                continuous_states_ports.push((port_id, storage_dim));
                continuous_tangent_ports.push((port_id, tangent_dim));
            }

            // Collect continuous state manifolds
            continuous_manifolds_data.extend(block.iter_continuous_states().filter_map(
                |&port_id| {
                    topo.get_port_data(port_id).ok().and_then(|port| {
                        if let PortKind::State(spec) = port.kind() {
                            Some((port_id, spec.manifold()))
                        } else {
                            None
                        }
                    })
                },
            ));

            discrete_states_ports.extend(block.iter_discrete_states().filter_map(|&port_id| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim()))
            }));

            parameter_ports.extend(block.iter_parameters().filter_map(|&port_id| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim()))
            }));
        }

        // Also collect top-level system inputs/outputs
        // These are SystemInput / SystemOutput ports that connect to external world
        let root_system = topo.get_root_system()?;
        let mut root_inputs: Vec<_> = root_system.iter_inputs().collect();
        root_inputs.sort_by_key(|(name, _)| *name);
        let inputs =
            SignalMapping::from_ports_iter(root_inputs.into_iter().filter_map(|(_, &port_id)| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim()))
            }));

        let mut root_outputs: Vec<_> = root_system.iter_outputs().collect();
        root_outputs.sort_by_key(|(name, _)| *name);
        let outputs =
            SignalMapping::from_ports_iter(root_outputs.into_iter().filter_map(|(_, &port_id)| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim()))
            }));

        Ok(Self {
            continuous_states: SignalMapping::from_ports(&continuous_states_ports),
            continuous_tangents: SignalMapping::from_ports(&continuous_tangent_ports),
            discrete_states: SignalMapping::from_ports(&discrete_states_ports),
            parameters: SignalMapping::from_ports(&parameter_ports),
            inputs,
            outputs,
            continuous_manifolds: ManifoldMapping::from_ports(&continuous_manifolds_data),
        })
    }

    /// 获取模型的维度信息。
    pub(crate) fn dimensions(&self) -> ModelDimensions {
        ModelDimensions {
            n_continuous_states: self.continuous_states.total_size(),
            n_discrete_states: self.discrete_states.total_size(),
            n_parameters: self.parameters.total_size(),
            n_inputs: self.inputs.total_size(),
            n_outputs: self.outputs.total_size(),
        }
    }

    pub(crate) fn build_manifold_segments_plan(&self) -> FlyRulerResult<Vec<ManifoldSegment>> {
        let mut segments = Vec::new();

        for (port_id, manifold) in self.continuous_manifolds.iter() {
            if let (Some((state_start, state_dim)), Some((tangent_start, tangent_dim))) = (
                self.continuous_states.get_layout(port_id),
                self.continuous_tangents.get_layout(port_id),
            ) {
                let representation = match manifold {
                    Manifold::Euclidean => None,
                    Manifold::SO3 => Some(manifold.try_get_so3_representation(state_dim)?),
                };
                segments.push(ManifoldSegment {
                    port_id,
                    manifold,
                    representation,
                    storage_start: state_start,
                    storage_end: state_start + state_dim.num_elements(),
                    tangent_start,
                    tangent_end: tangent_start + tangent_dim.num_elements(),
                    storage_shape: state_dim.to_vec(),
                });
            }
        }

        segments.sort_by_key(|segment| segment.storage_start);
        Ok(segments)
    }
}

#[cfg(test)]
mod tests {
    use slotmap::SlotMap;

    use crate::compiler::layout::{ModelDimensions, SignalMapping, VectorLayout};
    use crate::compiler::test_utils::{create_simple_topology, create_two_block_topology};
    use crate::ids::PortId;
    use crate::model::Topology;
    use crate::model::types::{DType, Dimension, Manifold, OutputSource, SO3Representation};

    impl SignalMapping {
        /// 获取端口的起始索引。
        pub(crate) fn get_start(&self, port: PortId) -> Option<usize> {
            self.port_layout.get(&port).map(|(start, _)| *start)
        }

        /// 获取端口的大小。
        pub(crate) fn get_size(&self, port: PortId) -> Option<usize> {
            self.port_layout
                .get(&port)
                .map(|(_, dim)| dim.num_elements())
        }
    }

    #[test]
    fn test_signal_mapping_from_single_port() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[(p1, Dimension::Vector(5))]);

        assert_eq!(mapping.total_size(), 5);
        assert_eq!(mapping.get_layout(p1), Some((0, Dimension::Vector(5))));
        assert_eq!(mapping.get_start(p1), Some(0));
        assert_eq!(mapping.get_size(p1), Some(5));
    }

    #[test]
    fn test_signal_mapping_from_multiple_ports() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p3 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[
            (p1, Dimension::Vector(3)),
            (p2, Dimension::Vector(2)),
            (p3, Dimension::Vector(4)),
        ]);

        assert_eq!(mapping.total_size(), 9);
        assert_eq!(mapping.get_layout(p1), Some((0, Dimension::Vector(3))));
        assert_eq!(mapping.get_layout(p2), Some((3, Dimension::Vector(2))));
        assert_eq!(mapping.get_layout(p3), Some((5, Dimension::Vector(4))));
    }

    #[test]
    fn test_signal_mapping_iter() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());

        let mapping =
            SignalMapping::from_ports(&[(p1, Dimension::Vector(2)), (p2, Dimension::Vector(3))]);

        let items: Vec<_> = mapping.iter().collect();
        assert_eq!(items.len(), 2);

        // Verify all items are present (order might vary)
        assert!(items.contains(&(p1, 0, Dimension::Vector(2))));
        assert!(items.contains(&(p2, 2, Dimension::Vector(3))));
    }

    #[test]
    fn test_signal_mapping_missing_port() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p_missing = ports.insert(());

        let mapping =
            SignalMapping::from_ports(&[(p1, Dimension::Scalar()), (p2, Dimension::Scalar())]);

        assert_eq!(mapping.get_layout(p_missing), None);
        assert_eq!(mapping.get_start(p_missing), None);
        assert_eq!(mapping.get_size(p_missing), None);
    }

    #[test]
    fn test_so3_state_has_three_dimensional_tangent_layout() {
        let mut topo = Topology::new();
        let root = topo.get_root_id();
        let block = topo.add_block(root, "attitude").unwrap();
        topo.add_state_to_block(
            block,
            "quat",
            Dimension::Vector(4),
            Manifold::SO3,
            DType::Float,
        )
        .unwrap();

        let layout = VectorLayout::from_topology(&topo).unwrap();

        assert_eq!(layout.continuous_states.total_size(), 4);
        assert_eq!(layout.continuous_tangents.total_size(), 3);
        let segments = layout.build_manifold_segments_plan().unwrap();
        assert_eq!(segments.len(), 1);
        assert_eq!(
            segments[0].representation,
            Some(SO3Representation::Quaternion)
        );
        assert_eq!((segments[0].storage_start, segments[0].storage_end), (0, 4));
        assert_eq!((segments[0].tangent_start, segments[0].tangent_end), (0, 3));
    }

    #[test]
    fn test_so3_rotation_matrix_has_three_dimensional_tangent_layout() {
        let mut topo = Topology::new();
        let root = topo.get_root_id();
        let block = topo.add_block(root, "attitude").unwrap();
        topo.add_state_to_block(
            block,
            "rotation_matrix",
            Dimension::Matrix(3, 3),
            Manifold::SO3,
            DType::Float,
        )
        .unwrap();

        let layout = VectorLayout::from_topology(&topo).unwrap();
        let segments = layout.build_manifold_segments_plan().unwrap();

        assert_eq!(layout.continuous_states.total_size(), 9);
        assert_eq!(layout.continuous_tangents.total_size(), 3);
        assert_eq!(
            segments[0].representation,
            Some(SO3Representation::RotationMatrix)
        );
        assert_eq!(segments[0].storage_shape, vec![3, 3]);
        assert_eq!((segments[0].storage_start, segments[0].storage_end), (0, 9));
        assert_eq!((segments[0].tangent_start, segments[0].tangent_end), (0, 3));
    }

    #[test]
    fn test_mixed_manifold_segments_preserve_storage_and_tangent_offsets() {
        let mut topo = Topology::new();
        let root = topo.get_root_id();
        let block = topo.add_block(root, "vehicle").unwrap();
        topo.add_state_to_block(
            block,
            "position",
            Dimension::Vector(3),
            Manifold::Euclidean,
            DType::Float,
        )
        .unwrap();
        topo.add_state_to_block(
            block,
            "quat",
            Dimension::Vector(4),
            Manifold::SO3,
            DType::Float,
        )
        .unwrap();
        topo.add_state_to_block(
            block,
            "rotation_matrix",
            Dimension::Matrix(3, 3),
            Manifold::SO3,
            DType::Float,
        )
        .unwrap();

        let layout = VectorLayout::from_topology(&topo).unwrap();
        let segments = layout.build_manifold_segments_plan().unwrap();

        assert_eq!(layout.continuous_states.total_size(), 16);
        assert_eq!(layout.continuous_tangents.total_size(), 9);
        assert_eq!(segments.len(), 3);
        assert_eq!(segments[0].manifold, Manifold::Euclidean);
        assert_eq!(segments[0].representation, None);
        assert_eq!((segments[0].storage_start, segments[0].storage_end), (0, 3));
        assert_eq!((segments[0].tangent_start, segments[0].tangent_end), (0, 3));
        assert_eq!(
            segments[1].representation,
            Some(SO3Representation::Quaternion)
        );
        assert_eq!((segments[1].storage_start, segments[1].storage_end), (3, 7));
        assert_eq!((segments[1].tangent_start, segments[1].tangent_end), (3, 6));
        assert_eq!(
            segments[2].representation,
            Some(SO3Representation::RotationMatrix)
        );
        assert_eq!(
            (segments[2].storage_start, segments[2].storage_end),
            (7, 16)
        );
        assert_eq!((segments[2].tangent_start, segments[2].tangent_end), (6, 9));
    }

    #[test]
    fn test_vector_layout_new() {
        let layout = VectorLayout::default();
        let dims = layout.dimensions();

        assert_eq!(dims.n_continuous_states, 0);
        assert_eq!(dims.n_discrete_states, 0);
        assert_eq!(dims.n_parameters, 0);
        assert_eq!(dims.n_inputs, 0);
        assert_eq!(dims.n_outputs, 0);
    }

    #[test]
    fn test_vector_layout_from_simple_topology() {
        let (topo, _block_id, _input_port, _output_port) = create_simple_topology();

        let layout = VectorLayout::from_topology(&topo).unwrap();
        let dims = layout.dimensions();

        // Simple topology has 1 input and 1 output
        assert_eq!(dims.n_inputs, 1);
        assert_eq!(dims.n_outputs, 1);
        assert_eq!(dims.n_continuous_states, 0);
    }

    #[test]
    fn test_vector_layout_dimensions() {
        let layout = VectorLayout::default();
        let dims: ModelDimensions = layout.dimensions();

        assert_eq!(dims.n_continuous_states, 0);
        assert_eq!(dims.n_discrete_states, 0);
        assert_eq!(dims.n_parameters, 0);
        assert_eq!(dims.n_inputs, 0);
        assert_eq!(dims.n_outputs, 0);
    }

    #[test]
    fn test_vector_layout_from_two_block_topology() {
        let (topo, _b1, _b2, _b1_out, _b2_in, _b2_out, _) = create_two_block_topology();

        let layout = VectorLayout::from_topology(&topo).unwrap();
        let dims = layout.dimensions();

        // Two blocks connected: system input: None, system output: block2's output
        assert_eq!(dims.n_inputs, 0); // No exposed inputs
        assert_eq!(dims.n_outputs, 1); // block2's output
    }

    #[test]
    fn test_compiler_analysis_dimensions() {
        let (topo, _, _, _) = create_simple_topology();

        let layout = VectorLayout::from_topology(&topo).unwrap();

        let dims = layout.dimensions();
        assert_eq!(dims.n_inputs, 1);
        assert_eq!(dims.n_outputs, 1);
    }

    #[test]
    fn test_vector_layout_multiple_signals_same_block() {
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        let block1 = topo.add_block(root, "Block1").unwrap();

        // Create multiple ports with different dimensions
        let p1 = topo
            .add_output_to_block(
                block1,
                "out1",
                Dimension::Vector(3),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();
        let p2 = topo
            .add_output_to_block(
                block1,
                "out2",
                Dimension::Vector(2),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        let sp1 = topo
            .add_output_to_system(root, "out1", Dimension::Vector(3), DType::Float)
            .unwrap();
        let sp2 = topo
            .add_output_to_system(root, "out2", Dimension::Vector(2), DType::Float)
            .unwrap();
        topo.connect(p1, sp1).unwrap();
        topo.connect(p2, sp2).unwrap();

        let layout = VectorLayout::from_topology(&topo).unwrap();

        // Verify that both ports have entries in the layout
        assert!(layout.outputs.get_layout(sp1).is_some());
        assert!(layout.outputs.get_layout(sp2).is_some());

        // Verify that total size includes both
        let dims = layout.dimensions();
        assert_eq!(dims.n_outputs, 5); // 3 + 2
    }

    #[test]
    fn test_signal_mapping_offset_calculations() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p3 = ports.insert(());
        let p4 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[
            (p1, Dimension::Vector(5)),
            (p2, Dimension::Vector(3)),
            (p3, Dimension::Vector(4)),
            (p4, Dimension::Vector(2)),
        ]);

        // Verify cumulative offsets
        assert_eq!(mapping.get_start(p1), Some(0));
        assert_eq!(mapping.get_start(p2), Some(5));
        assert_eq!(mapping.get_start(p3), Some(8));
        assert_eq!(mapping.get_start(p4), Some(12));

        // Verify total size
        assert_eq!(mapping.total_size(), 14);
    }

    #[test]
    fn test_signal_mapping_preserves_port_order() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p3 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[
            (p1, Dimension::Vector(2)),
            (p2, Dimension::Vector(3)),
            (p3, Dimension::Scalar()),
        ]);

        let mut items: Vec<_> = mapping.iter().collect();
        items.sort_by_key(|&(_, start, _)| start);

        // Verify order is maintained by start offset
        assert_eq!(items[0].0, p1);
        assert_eq!(items[1].0, p2);
        assert_eq!(items[2].0, p3);
    }
}
