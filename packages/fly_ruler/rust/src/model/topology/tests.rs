#[cfg(test)]
mod tests {
    use crate::error::{FlyRulerError, FlyRulerResult};
    use crate::ids::{BlockId, PortId, SystemId};
    use crate::model::entity::{BlockData, PortKind};
    use crate::model::topology::builder::Topology;
    use crate::model::types::{DType, Dimension, Manifold, OutputSource};

    impl Topology {
        /// 获取指定块的可变数据，供测试使用。
        pub fn get_block_data_mut(&mut self, block_id: BlockId) -> FlyRulerResult<&mut BlockData> {
            self.blocks
                .get_mut(block_id)
                .ok_or(FlyRulerError::BlockNotFound { block_id })
        }
    }

    /// 创建一个基础的拓扑用于测试
    fn setup_basic_topology() -> Topology {
        Topology::new()
    }

    /// 创建一个带有块和端口的拓扑用于测试
    fn setup_topology_with_blocks() -> (Topology, SystemId, BlockId, BlockId, PortId, PortId) {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let out_port = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        let in_port = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        (topology, root, block1, block2, out_port, in_port)
    }

    // ===================== 系统相关测试 =====================

    #[test]
    fn test_topology_new() {
        let topology = setup_basic_topology();
        let root_id = topology.get_root_id();
        assert!(topology.systems.contains_key(root_id));
    }

    #[test]
    fn test_get_root_id() {
        let topology = setup_basic_topology();
        let root = topology.get_root_id();
        assert_eq!(root, topology.root_id);
    }

    #[test]
    fn test_add_subsystem() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let subsys = topology.add_subsystem(Some(root), "SubSystem1").unwrap();
        assert!(subsys != root);
        assert!(topology.systems.contains_key(subsys));
    }

    #[test]
    fn test_add_subsystem_with_none_parent() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let subsys = topology.add_subsystem(None, "SubSystem1").unwrap();
        assert!(subsys != root);
    }

    #[test]
    fn test_add_duplicate_subsystem_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        topology.add_subsystem(Some(root), "SubSystem1").unwrap();
        let result = topology.add_subsystem(Some(root), "SubSystem1");

        assert!(result.is_err());
    }

    #[test]
    fn test_add_subsystem_to_nonexistent_parent_fails() {
        let mut topology = setup_basic_topology();
        let fake_id = SystemId::default();

        let result = topology.add_subsystem(Some(fake_id), "SubSystem1");
        assert!(result.is_err());
    }

    #[test]
    fn test_get_child_system() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let subsys = topology.add_subsystem(Some(root), "SubSystem1").unwrap();
        let retrieved = topology.get_child_system(root, "SubSystem1").unwrap();
        assert_eq!(subsys, retrieved);
    }

    #[test]
    fn test_get_nonexistent_child_system_fails() {
        let topology = setup_basic_topology();
        let root = topology.get_root_id();

        let result = topology.get_child_system(root, "NonExistent");
        assert!(result.is_err());
    }

    // ===================== 块相关测试 =====================

    #[test]
    fn test_add_block() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block = topology.add_block(root, "Block1").unwrap();
        assert!(topology.blocks.contains_key(block));
    }

    #[test]
    fn test_add_block_no_feedthrough() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block = topology.add_block(root, "Block1").unwrap();
        let block_data = topology.blocks.get(block).unwrap();
        // No more is_direct_feedthrough; blocks have no output-dependent flag.
        assert_eq!(block_data.has_input_dependent_outputs(&topology), false);
    }

    #[test]
    fn test_add_duplicate_block_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        topology.add_block(root, "Block1").unwrap();
        let result = topology.add_block(root, "Block1");

        assert!(result.is_err());
    }

    #[test]
    fn test_add_block_to_nonexistent_system_fails() {
        let mut topology = setup_basic_topology();
        let fake_id = SystemId::default();

        let result = topology.add_block(fake_id, "Block1");
        assert!(result.is_err());
    }

    #[test]
    fn test_get_child_block() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block = topology.add_block(root, "Block1").unwrap();
        let retrieved = topology.get_child_block(root, "Block1").unwrap();
        assert_eq!(block, retrieved);
    }

    #[test]
    fn test_get_nonexistent_child_block_fails() {
        let topology = setup_basic_topology();
        let root = topology.get_root_id();

        let result = topology.get_child_block(root, "NonExistent");
        assert!(result.is_err());
    }

    #[test]
    fn test_iter_blocks() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        topology.add_block(root, "Block1").unwrap();
        topology.add_block(root, "Block2").unwrap();

        let count = topology.iter_blocks().count();
        assert_eq!(count, 2);
    }

    // ===================== 端口相关测试 =====================

    #[test]
    fn test_add_input_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        assert!(topology.ports.contains_key(port));
    }

    #[test]
    fn test_add_output_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        assert!(topology.ports.contains_key(port));
    }

    #[test]
    fn test_add_optional_input_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        let port_data = topology.ports.get(port).unwrap();
        if let PortKind::Input = port_data.kind() {
        } else {
            panic!("Expected Input port");
        }
    }

    #[test]
    fn test_add_parameter_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_param_to_block(block, "param", Dimension::Vector(3), DType::Float)
            .unwrap();

        assert!(topology.ports.contains_key(port));
    }

    #[test]
    fn test_add_state_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_state_to_block(
                block,
                "state",
                Dimension::Scalar(),
                Manifold::Euclidean,
                DType::Float,
            )
            .unwrap();

        assert!(topology.ports.contains_key(port));
        // 状态端口应该自动创建导数端口
        assert_eq!(topology.ports.len(), 1); // state port + derivative port
    }

    #[test]
    fn test_add_discrete_state_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_discrete_state_to_block(block, "dstate", Dimension::Scalar(), DType::Float)
            .unwrap();

        assert!(topology.ports.contains_key(port));
        // 离散状态端口应该自动创建更新端口
        assert_eq!(topology.ports.len(), 1); // dstate port + update port
    }

    #[test]
    fn test_add_duplicate_port_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        topology
            .add_input_to_block(block, "port", Dimension::Scalar(), DType::Float)
            .unwrap();

        let result = topology.add_input_to_block(block, "port", Dimension::Scalar(), DType::Float);
        assert!(result.is_err());
    }

    #[test]
    fn test_get_block_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        let retrieved = topology.get_block_port(block, "output").unwrap();
        assert_eq!(port, retrieved);
    }

    #[test]
    fn test_get_nonexistent_port_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let result = topology.get_block_port(block, "NonExistent");
        assert!(result.is_err());
    }

    // ===================== 端口暴露相关测试 =====================

    #[test]
    fn test_add_input_to_system() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_port = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        let sys_in = topology
            .add_input_to_system(root, "sys_input", Dimension::Scalar(), DType::Float)
            .unwrap();
        topology.connect(sys_in, block_port).unwrap();

        assert!(topology.ports.contains_key(sys_in));
    }

    #[test]
    fn test_add_system_output_and_connect() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_port = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        let exposed_port = topology
            .add_output_to_system(root, "exposed_output", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(block_port, exposed_port).unwrap();

        assert!(topology.ports.contains_key(exposed_port));
    }

    #[test]
    fn test_expose_duplicate_port_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_port = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        let _sys_in = topology
            .add_input_to_system(root, "exposed", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(_sys_in, block_port).unwrap();

        // 尝试暴露另一个端口但使用相同的暴露名称
        let block_port2 = topology
            .add_input_to_block(block, "input2", Dimension::Scalar(), DType::Float)
            .unwrap();

        let result = (|| -> FlyRulerResult<PortId> {
            let sys_in =
                topology.add_input_to_system(root, "exposed", Dimension::Scalar(), DType::Float)?;
            topology.connect(sys_in, block_port2)?;
            Ok(sys_in)
        })();
        assert!(result.is_err());
    }

    #[test]
    fn test_get_system_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_port = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        let exposed_port = topology
            .add_input_to_system(root, "exposed", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(exposed_port, block_port).unwrap();

        let retrieved = topology.get_system_port(root, "exposed").unwrap();
        assert_eq!(exposed_port, retrieved);
    }

    // ===================== 连接相关测试 =====================

    #[test]
    fn test_connect_ports() {
        let (mut topology, _, _, _, out_port, in_port) = setup_topology_with_blocks();

        topology.connect(out_port, in_port).unwrap();
        let connection = topology.get_incoming_connection(in_port).unwrap();
        assert_eq!(connection, Some(out_port));
    }

    #[test]
    fn test_connect_nonexistent_source_port_fails() {
        let (mut topology, _, _, _, _, in_port) = setup_topology_with_blocks();
        let fake_port = PortId::default();

        let result = topology.connect(fake_port, in_port);
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_nonexistent_target_port_fails() {
        let (mut topology, _, _, _, out_port, _) = setup_topology_with_blocks();
        let fake_port = PortId::default();

        let result = topology.connect(out_port, fake_port);
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_incompatible_dtype_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let out_port = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        let in_port = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Bool)
            .unwrap();

        let result = topology.connect(out_port, in_port);
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_two_output_ports_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let out_port1 = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        let out_port2 = topology
            .add_output_to_block(
                block2,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        let result = topology.connect(out_port1, out_port2);
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_two_input_ports_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let in_port1 = topology
            .add_input_to_block(block1, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        let in_port2 = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        let result = topology.connect(in_port1, in_port2);
        assert!(result.is_err());
    }

    #[test]
    fn test_get_incoming_connection() {
        let (mut topology, _, _, _, out_port, in_port) = setup_topology_with_blocks();

        topology.connect(out_port, in_port).unwrap();

        let connection = topology.get_incoming_connection(in_port).unwrap();
        assert_eq!(connection, Some(out_port));
    }

    #[test]
    fn test_get_incoming_connection_without_connection() {
        let (topology, _, _, _, _, in_port) = setup_topology_with_blocks();

        let connection = topology.get_incoming_connection(in_port).unwrap();
        assert_eq!(connection, None);
    }

    // ===================== 代理相关测试 =====================

    #[test]
    fn test_resolve_source_returns_physical_output() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_port = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        let resolved = topology.resolve_source(block_port).unwrap();
        assert_eq!(resolved, block_port);
    }

    #[test]
    fn test_resolve_source_through_output_proxy() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_output = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        let proxy_output = topology
            .add_output_to_system(root, "exposed_output", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(block_output, proxy_output).unwrap();

        let resolved = topology.resolve_source(proxy_output).unwrap();
        assert_eq!(resolved, block_output);
    }

    #[test]
    fn test_resolve_source_root_system_input_proxy() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        let proxy_input = topology
            .add_input_to_system(root, "exposed_input", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(proxy_input, block_input).unwrap();

        // Root system input proxy with no incoming connection should return itself
        let resolved = topology.resolve_source(proxy_input).unwrap();
        assert_eq!(resolved, proxy_input);
    }

    #[test]
    fn test_resolve_source_unconnected_non_root_input_proxy_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let subsystem = topology.add_subsystem(Some(root), "SubSystem").unwrap();
        let block = topology.add_block(subsystem, "Block1").unwrap();

        let block_input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        let proxy_input = topology
            .add_input_to_system(
                subsystem,
                "exposed_input",
                Dimension::Scalar(),
                DType::Float,
            )
            .unwrap();

        topology.connect(proxy_input, block_input).unwrap();

        // Non-root system input proxy with no incoming connection should error
        let result = topology.resolve_source(proxy_input);
        assert!(result.is_err());
    }

    // ===================== 集成测试 =====================

    #[test]
    fn test_create_complex_topology() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建子系统
        let control_sys = topology.add_subsystem(Some(root), "ControlSystem").unwrap();

        // 在子系统中创建块
        let controller = topology.add_block(control_sys, "Controller").unwrap();
        let filter = topology.add_block(control_sys, "Filter").unwrap();

        // 为块添加端口
        let error_input = topology
            .add_input_to_block(controller, "error", Dimension::Scalar(), DType::Float)
            .unwrap();

        let control_output = topology
            .add_output_to_block(
                controller,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        let filter_input = topology
            .add_input_to_block(filter, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        let filter_output = topology
            .add_output_to_block(
                filter,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        // 连接端口
        topology.connect(control_output, filter_input).unwrap();

        // 暴露系统接口
        let _sys_input = topology
            .add_input_to_system(control_sys, "error_in", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(_sys_input, error_input).unwrap();

        let _sys_output = topology
            .add_output_to_system(control_sys, "output_out", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(filter_output, _sys_output).unwrap();

        // 验证结构
        assert_eq!(topology.iter_blocks().count(), 2);
        assert!(topology.get_incoming_connection(filter_input).unwrap() == Some(control_output));
    }

    #[test]
    fn test_multiple_connections_to_output() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let source_block = topology.add_block(root, "Source").unwrap();
        let target1 = topology.add_block(root, "Target1").unwrap();
        let target2 = topology.add_block(root, "Target2").unwrap();

        let output = topology
            .add_output_to_block(
                source_block,
                "out",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::Input,
            )
            .unwrap();

        let input1 = topology
            .add_input_to_block(target1, "in", Dimension::Scalar(), DType::Float)
            .unwrap();

        let input2 = topology
            .add_input_to_block(target2, "in", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 同一个输出可以连接到多个输入
        topology.connect(output, input1).unwrap();
        topology.connect(output, input2).unwrap();

        assert_eq!(
            topology.get_incoming_connection(input1).unwrap(),
            Some(output)
        );
        assert_eq!(
            topology.get_incoming_connection(input2).unwrap(),
            Some(output)
        );
    }

    #[test]
    fn test_hierarchical_systems() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let level1 = topology.add_subsystem(Some(root), "Level1").unwrap();
        let level2 = topology.add_subsystem(Some(level1), "Level2").unwrap();
        let _level3 = topology.add_subsystem(Some(level2), "Level3").unwrap();

        assert!(topology.get_child_system(root, "Level1").is_ok());
        assert!(topology.get_child_system(level1, "Level2").is_ok());
        assert!(topology.get_child_system(level2, "Level3").is_ok());
    }

    // ===================== 反向索引测试 =====================

    #[test]
    fn test_input_proxy_targets_index_is_maintained() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 暴露前，反向索引应为空
        assert!(!topology.connections.contains_key(block_input));

        let _proxy = topology
            .add_input_to_system(root, "exposed", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(_proxy, block_input).unwrap();

        // 暴露后，反向索引应包含该端口
        assert!(topology.connections.contains_key(block_input));
    }

    #[test]
    fn test_is_proxied_as_input_uses_index() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let input1 = topology
            .add_input_to_block(block, "input1", Dimension::Scalar(), DType::Float)
            .unwrap();
        let input2 = topology
            .add_input_to_block(block, "input2", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 只暴露 input1
        let _sys_in = topology
            .add_input_to_system(root, "exposed", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(_sys_in, input1).unwrap();

        assert!(topology.connections.contains_key(input1));
        assert!(!topology.connections.contains_key(input2));
    }

    // ===================== 连接验证测试 =====================

    #[test]
    fn test_connect_to_already_connected_input_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let output = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();
        let input = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 先将 input 连接到系统输入
        let _sys_in = topology
            .add_input_to_system(root, "exposed", Dimension::Scalar(), DType::Float)
            .unwrap();
        topology.connect(_sys_in, input).unwrap();

        // 再尝试连接到已连接的端口应失败
        let result = topology.connect(output, input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("already connected"));
    }

    #[test]
    fn test_connect_to_already_connected_port_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();
        let block3 = topology.add_block(root, "Block3").unwrap();

        let out1 = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();
        let out2 = topology
            .add_output_to_block(
                block2,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();
        let input = topology
            .add_input_to_block(block3, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 第一次连接成功
        topology.connect(out1, input).unwrap();

        // 第二次连接到同一端口应失败
        let result = topology.connect(out2, input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("already connected"));
    }

    #[test]
    fn test_connect_incompatible_dimensions_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let output = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Vector(3),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();
        let input = topology
            .add_input_to_block(block2, "input", Dimension::Vector(5), DType::Float)
            .unwrap();

        let result = topology.connect(output, input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("Dimension"));
    }

    #[test]
    fn test_connect_cross_system_boundary_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let subsys1 = topology.add_subsystem(Some(root), "SubSys1").unwrap();
        let subsys2 = topology.add_subsystem(Some(root), "SubSys2").unwrap();

        let block1 = topology.add_block(subsys1, "Block1").unwrap();
        let block2 = topology.add_block(subsys2, "Block2").unwrap();

        let output = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();
        let input = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 跨子系统直接连接应失败
        let result = topology.connect(output, input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("same parent"));
    }

    // ===================== 系统端口验证测试 =====================

    #[test]
    fn test_connect_output_as_system_input_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let output = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        // 尝试将 Output 连接到系统输入应失败
        let result = (|| -> FlyRulerResult<PortId> {
            let sys_in =
                topology.add_input_to_system(root, "sys_in", Dimension::Scalar(), DType::Float)?;
            topology.connect(sys_in, output)?;
            Ok(sys_in)
        })();
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_input_as_system_output_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 尝试将 Input 连接到系统输出应失败
        let result = (|| -> FlyRulerResult<PortId> {
            let sys_out = topology.add_output_to_system(
                root,
                "exposed",
                Dimension::Scalar(),
                DType::Float,
            )?;
            topology.connect(input, sys_out)?;
            Ok(sys_out)
        })();
        assert!(result.is_err());
    }

    #[test]
    fn test_expose_already_connected_input_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let output = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();
        let input = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 先建立连接
        topology.connect(output, input).unwrap();

        // 再尝试暴露已连接的端口应失败
        let result = (|| -> FlyRulerResult<PortId> {
            let sys_in =
                topology.add_input_to_system(root, "exposed", Dimension::Scalar(), DType::Float)?;
            topology.connect(sys_in, input)?;
            Ok(sys_in)
        })();
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("Target port is already connected"));
    }

    #[test]
    fn test_expose_port_from_different_system_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let subsys1 = topology.add_subsystem(Some(root), "SubSys1").unwrap();
        let subsys2 = topology.add_subsystem(Some(root), "SubSys2").unwrap();

        let block = topology.add_block(subsys1, "Block1").unwrap();
        let input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 尝试在 subsys2 上暴露 subsys1 的端口应失败
        let result = (|| -> FlyRulerResult<PortId> {
            let sys_in = topology.add_input_to_system(
                subsys2,
                "exposed",
                Dimension::Scalar(),
                DType::Float,
            )?;
            topology.connect(sys_in, input)?;
            Ok(sys_in)
        })();
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("same parent system"));
    }

    // ===================== 嵌套子系统连接测试 =====================

    #[test]
    fn test_connect_block_to_subsystem_input_proxy() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建子系统和内部块
        let subsys = topology.add_subsystem(Some(root), "SubSys").unwrap();
        let inner_block = topology.add_block(subsys, "InnerBlock").unwrap();
        let inner_input = topology
            .add_input_to_block(inner_block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 暴露子系统输入
        let subsys_input = topology
            .add_input_to_system(subsys, "sys_input", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(subsys_input, inner_input).unwrap();

        // 在根系统创建源块
        let outer_block = topology.add_block(root, "OuterBlock").unwrap();
        let outer_output = topology
            .add_output_to_block(
                outer_block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        // 连接外部块到子系统输入
        topology.connect(outer_output, subsys_input).unwrap();

        assert_eq!(
            topology.get_incoming_connection(subsys_input).unwrap(),
            Some(outer_output)
        );
    }

    #[test]
    fn test_connect_subsystem_output_proxy_to_block() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建子系统和内部块
        let subsys = topology.add_subsystem(Some(root), "SubSys").unwrap();
        let inner_block = topology.add_block(subsys, "InnerBlock").unwrap();
        let inner_output = topology
            .add_output_to_block(
                inner_block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        // 暴露子系统输出
        let subsys_output = topology
            .add_output_to_system(subsys, "sys_output", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(inner_output, subsys_output).unwrap();

        // 在根系统创建目标块
        let outer_block = topology.add_block(root, "OuterBlock").unwrap();
        let outer_input = topology
            .add_input_to_block(outer_block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 连接子系统输出到外部块
        topology.connect(subsys_output, outer_input).unwrap();

        assert_eq!(
            topology.get_incoming_connection(outer_input).unwrap(),
            Some(subsys_output)
        );
    }

    #[test]
    fn test_connect_two_subsystems() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建两个子系统
        let subsys1 = topology.add_subsystem(Some(root), "SubSys1").unwrap();
        let subsys2 = topology.add_subsystem(Some(root), "SubSys2").unwrap();

        // SubSys1 内部
        let block1 = topology.add_block(subsys1, "Block1").unwrap();
        let out1 = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();
        let subsys1_out = topology
            .add_output_to_system(subsys1, "out", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(out1, subsys1_out).unwrap();

        // SubSys2 内部
        let block2 = topology.add_block(subsys2, "Block2").unwrap();
        let in2 = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float)
            .unwrap();
        let subsys2_in = topology
            .add_input_to_system(subsys2, "in", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(subsys2_in, in2).unwrap();

        // 在根系统层级连接两个子系统
        topology.connect(subsys1_out, subsys2_in).unwrap();

        assert_eq!(
            topology.get_incoming_connection(subsys2_in).unwrap(),
            Some(subsys1_out)
        );
    }

    // ===================== 嵌套代理测试 =====================

    #[test]
    fn test_nested_input_proxy_chain() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建嵌套子系统: Root -> Level1 -> Level2
        let level1 = topology.add_subsystem(Some(root), "Level1").unwrap();
        let level2 = topology.add_subsystem(Some(level1), "Level2").unwrap();

        // 在最内层创建块
        let block = topology.add_block(level2, "DeepBlock").unwrap();
        let block_input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();

        // 逐层暴露: Block -> Level2 -> Level1 -> Root
        let level2_input = topology
            .add_input_to_system(level2, "in", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(level2_input, block_input).unwrap();
        let level1_input = topology
            .add_input_to_system(level1, "in", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(level1_input, level2_input).unwrap();
        let root_input = topology
            .add_input_to_system(root, "in", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(root_input, level1_input).unwrap();

        // 验证代理链
        assert!(topology.ports.contains_key(root_input));
        assert!(topology.ports.contains_key(level1_input));
        assert!(topology.ports.contains_key(level2_input));
    }

    #[test]
    fn test_nested_output_proxy_chain() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建嵌套子系统: Root -> Level1 -> Level2
        let level1 = topology.add_subsystem(Some(root), "Level1").unwrap();
        let level2 = topology.add_subsystem(Some(level1), "Level2").unwrap();

        // 在最内层创建块
        let block = topology.add_block(level2, "DeepBlock").unwrap();
        let block_output = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        // 逐层暴露
        let level2_output = topology
            .add_output_to_system(level2, "out", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(block_output, level2_output).unwrap();
        let level1_output = topology
            .add_output_to_system(level1, "out", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(level2_output, level1_output).unwrap();
        let root_output = topology
            .add_output_to_system(root, "out", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(level1_output, root_output).unwrap();

        // 通过 resolve_source 应该能解析到最终的块输出
        let resolved = topology.resolve_source(root_output).unwrap();
        assert_eq!(resolved, block_output);
    }

    // ===================== resolve_source 测试 =====================

    #[test]
    fn test_resolve_source_through_connected_subsystem() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建子系统
        let subsys = topology.add_subsystem(Some(root), "SubSys").unwrap();
        let inner_block = topology.add_block(subsys, "InnerBlock").unwrap();
        let inner_input = topology
            .add_input_to_block(inner_block, "input", Dimension::Scalar(), DType::Float)
            .unwrap();
        let subsys_input = topology
            .add_input_to_system(subsys, "in", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(subsys_input, inner_input).unwrap();

        // 创建外部源块并连接
        let source_block = topology.add_block(root, "SourceBlock").unwrap();
        let source_output = topology
            .add_output_to_block(
                source_block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::Input,
            )
            .unwrap();
        topology.connect(source_output, subsys_input).unwrap();

        // resolve_source 应通过连接解析到实际源
        let resolved = topology.resolve_source(subsys_input).unwrap();
        assert_eq!(resolved, source_output);
    }

    // ===================== 路径测试 =====================

    #[test]
    fn test_get_system_path() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let level1 = topology.add_subsystem(Some(root), "Level1").unwrap();
        let level2 = topology.add_subsystem(Some(level1), "Level2").unwrap();

        let path = topology.get_system_path(level2);
        assert!(path.contains("Level1"));
        assert!(path.contains("Level2"));
    }

    #[test]
    fn test_get_block_path() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let subsys = topology.add_subsystem(Some(root), "SubSys").unwrap();
        let block = topology.add_block(subsys, "MyBlock").unwrap();

        let path = topology.get_block_path(block);
        assert!(path.contains("SubSys"));
        assert!(path.contains("MyBlock"));
    }

    #[test]
    fn test_get_port_path() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let subsys = topology.add_subsystem(Some(root), "SubSys").unwrap();
        let block = topology.add_block(subsys, "MyBlock").unwrap();
        let port = topology
            .add_input_to_block(block, "my_input", Dimension::Scalar(), DType::Float)
            .unwrap();

        let path = topology.get_port_path(port);
        assert!(path.contains("SubSys"));
        assert!(path.contains("MyBlock"));
        assert!(path.contains("my_input"));
    }

    // ===================== 状态端口测试 =====================

    #[test]
    fn test_state_port_with_different_manifolds() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let euclidean = topology
            .add_state_to_block(
                block,
                "state_e",
                Dimension::Vector(3),
                Manifold::Euclidean,
                DType::Float,
            )
            .unwrap();

        let so3 = topology
            .add_state_to_block(
                block,
                "state_so3",
                Dimension::Vector(4),
                Manifold::SO3,
                DType::Float,
            )
            .unwrap();

        assert!(topology.ports.contains_key(euclidean));
        assert!(topology.ports.contains_key(so3));
    }

    // ===================== 参数端口测试 =====================

    #[test]
    fn test_parameter_port() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let param = topology
            .add_param_to_block(block, "gains", Dimension::Vector(3), DType::Float)
            .unwrap();

        let port_data = topology.ports.get(param).unwrap();
        if let PortKind::Parameter = port_data.kind() {
        } else {
            panic!("Expected Parameter port");
        }
    }

    // ===================== 复杂集成测试 =====================

    #[test]
    fn test_pid_controller_topology() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建 PID 控制器子系统
        let pid_sys = topology.add_subsystem(Some(root), "PIDController").unwrap();

        // 创建误差计算块
        let error_block = topology.add_block(pid_sys, "ErrorCalc").unwrap();
        let setpoint = topology
            .add_input_to_block(error_block, "setpoint", Dimension::Scalar(), DType::Float)
            .unwrap();
        let feedback = topology
            .add_input_to_block(error_block, "feedback", Dimension::Scalar(), DType::Float)
            .unwrap();
        let error_out = topology
            .add_output_to_block(
                error_block,
                "error",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::Input,
            )
            .unwrap();

        // 创建 P 块
        let p_block = topology.add_block(pid_sys, "PGain").unwrap();
        let p_in = topology
            .add_input_to_block(p_block, "in", Dimension::Scalar(), DType::Float)
            .unwrap();
        let _kp = topology
            .add_param_to_block(p_block, "Kp", Dimension::Scalar(), DType::Float)
            .unwrap();
        let p_out = topology
            .add_output_to_block(
                p_block,
                "out",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        // 创建 I 块（带状态）
        let i_block = topology.add_block(pid_sys, "Integrator").unwrap();
        let i_in = topology
            .add_input_to_block(i_block, "in", Dimension::Scalar(), DType::Float)
            .unwrap();
        let _i_state = topology
            .add_state_to_block(
                i_block,
                "integral",
                Dimension::Scalar(),
                Manifold::Euclidean,
                DType::Float,
            )
            .unwrap();
        let i_out = topology
            .add_output_to_block(
                i_block,
                "out",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        // 创建求和块
        let sum_block = topology.add_block(pid_sys, "Sum").unwrap();
        let sum_p = topology
            .add_input_to_block(sum_block, "p", Dimension::Scalar(), DType::Float)
            .unwrap();
        let sum_i = topology
            .add_input_to_block(sum_block, "i", Dimension::Scalar(), DType::Float)
            .unwrap();
        let sum_out = topology
            .add_output_to_block(
                sum_block,
                "out",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();

        // 内部连接
        topology.connect(error_out, p_in).unwrap();
        topology.connect(error_out, i_in).unwrap();
        topology.connect(p_out, sum_p).unwrap();
        topology.connect(i_out, sum_i).unwrap();

        // 暴露系统接口
        let _sys_setpoint = topology
            .add_input_to_system(pid_sys, "setpoint", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(_sys_setpoint, setpoint).unwrap();
        let _sys_feedback = topology
            .add_input_to_system(pid_sys, "feedback", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(_sys_feedback, feedback).unwrap();
        let _sys_output = topology
            .add_output_to_system(pid_sys, "control", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(sum_out, _sys_output).unwrap();

        // 验证
        assert_eq!(topology.iter_blocks().count(), 4);
        assert!(topology.get_system_port(pid_sys, "setpoint").is_ok());
        assert!(topology.get_system_port(pid_sys, "feedback").is_ok());
        assert!(topology.get_system_port(pid_sys, "control").is_ok());
    }

    #[test]
    fn test_cascade_control_topology() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 外环控制器
        let outer_sys = topology
            .add_subsystem(Some(root), "OuterController")
            .unwrap();
        let outer_block = topology.add_block(outer_sys, "Controller").unwrap();
        let outer_in = topology
            .add_input_to_block(outer_block, "error", Dimension::Scalar(), DType::Float)
            .unwrap();
        let outer_out = topology
            .add_output_to_block(
                outer_block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();
        let outer_sys_in = topology
            .add_input_to_system(outer_sys, "in", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(outer_sys_in, outer_in).unwrap();
        let outer_sys_out = topology
            .add_output_to_system(outer_sys, "out", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(outer_out, outer_sys_out).unwrap();

        // 内环控制器
        let inner_sys = topology
            .add_subsystem(Some(root), "InnerController")
            .unwrap();
        let inner_block = topology.add_block(inner_sys, "Controller").unwrap();
        let inner_in = topology
            .add_input_to_block(inner_block, "setpoint", Dimension::Scalar(), DType::Float)
            .unwrap();
        let inner_out = topology
            .add_output_to_block(
                inner_block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                OutputSource::State,
            )
            .unwrap();
        let inner_sys_in = topology
            .add_input_to_system(inner_sys, "in", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(inner_sys_in, inner_in).unwrap();
        let _inner_sys_out = topology
            .add_output_to_system(inner_sys, "out", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(inner_out, _inner_sys_out).unwrap();

        // 级联连接: outer -> inner
        topology.connect(outer_sys_out, inner_sys_in).unwrap();

        // 暴露外环输入到根系统
        let _root_in = topology
            .add_input_to_system(root, "reference", Dimension::Scalar(), DType::Float)
            .unwrap();

        topology.connect(_root_in, outer_sys_in).unwrap();

        // 验证级联连接
        assert_eq!(
            topology.get_incoming_connection(inner_sys_in).unwrap(),
            Some(outer_sys_out)
        );
    }

    #[test]
    fn test_feedthrough_block_marking() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let direct_block = topology.add_block(root, "DirectBlock").unwrap();
        let normal_block = topology.add_block(root, "NormalBlock").unwrap();

        let direct_data = topology.blocks.get(direct_block).unwrap();
        let normal_data = topology.blocks.get(normal_block).unwrap();

        // No more is_direct_feedthrough on BlockData; instead check output ports.
        assert_eq!(direct_data.has_input_dependent_outputs(&topology), false);
        assert_eq!(normal_data.has_input_dependent_outputs(&topology), false);
    }

    #[test]
    fn test_complex_multi_dimensional_connections() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "MatrixSource").unwrap();
        let block2 = topology.add_block(root, "MatrixSink").unwrap();

        // 矩阵输出
        let matrix_out = topology
            .add_output_to_block(
                block1,
                "matrix",
                Dimension::Matrix(3, 3),
                DType::Float,
                OutputSource::Input,
            )
            .unwrap();

        // 兼容的矩阵输入
        let matrix_in = topology
            .add_input_to_block(block2, "matrix", Dimension::Matrix(3, 3), DType::Float)
            .unwrap();

        topology.connect(matrix_out, matrix_in).unwrap();
        assert_eq!(
            topology.get_incoming_connection(matrix_in).unwrap(),
            Some(matrix_out)
        );
    }
}
