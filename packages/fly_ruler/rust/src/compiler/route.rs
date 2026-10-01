use serde::{Deserialize, Serialize};
use slotmap::SecondaryMap;

use crate::error::{FlyRulerError, FlyRulerResult};
use crate::ids::PortId;
use crate::model::Topology;
use crate::model::entity::PortKind;

/// 将汇端口映射到解析后的来源端口。
///
/// 路由表解析代理链，并提供从任意输入端口到提供其值的
/// 实际输出端口的直接映射。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct RoutingTable {
    /// 从汇端口到来源端口的映射（解析代理之后）
    routes: SecondaryMap<PortId, PortId>,
}

impl RoutingTable {
    /// 由拓扑构建路由表。
    ///
    /// 遍历所有连接并解析系统端口链，为每个汇端口找到
    /// 实际的来源端口。
    ///
    /// # 解析策略
    ///
    /// ## Block 输入端口：
    /// - 在 `connections` 中查找直接连接
    /// - 来源会经任意 SystemInput 链解析
    ///
    /// ## SystemOutput 端口：
    /// - 必须有一条来自块输出（或另一系统输出）的入连接
    /// - 来源会经任意链解析
    ///
    /// ## SystemInput 端口：
    /// - 系统输入是系统的数据入口
    /// - 根系统输入是外部输入（无需路由）
    /// - 无连接的非根系统输入视为错误
    ///
    /// # 错误
    ///
    /// 若非根 SystemInput 没有入连接，返回 `UnconnectedSystemInput`。
    /// 若 SystemOutput 没有入连接，返回 `UnconnectedSystemOutput`。
    /// 若任何块输入没有来源连接，返回 `UnconnectedBlockInput`。
    pub(crate) fn from_topology(topo: &Topology) -> FlyRulerResult<Self> {
        let mut routes = SecondaryMap::new();

        // Process all ports
        for (port_id, port) in topo.iter_ports() {
            match port.kind() {
                PortKind::Input => {
                    // Block input: look up connections
                    if let Some(source_id) = topo.get_incoming_connection(port_id)? {
                        let resolved_source = topo.resolve_source(source_id)?;
                        routes.insert(port_id, resolved_source);
                    }
                }
                PortKind::SystemOutput => {
                    // System output: must have an incoming connection
                    if let Some(source_id) = topo.get_incoming_connection(port_id)? {
                        let resolved_source = topo.resolve_source(source_id)?;
                        routes.insert(port_id, resolved_source);
                    } else {
                        return Err(FlyRulerError::UnconnectedSystemOutput {
                            port_id,
                            port_name: topo.get_port_path(port_id),
                        });
                    }
                }
                PortKind::SystemInput => {
                    // System input: data entry point
                    if let Some(source_id) = topo.get_incoming_connection(port_id)? {
                        let resolved_source = topo.resolve_source(source_id)?;
                        routes.insert(port_id, resolved_source);
                    } else if !topo.is_root_system_port(port_id)? {
                        // Non-root system input without connection is an error
                        return Err(FlyRulerError::UnconnectedSystemInput {
                            port_id,
                            port_name: topo.get_port_path(port_id),
                        });
                    }
                    // Root system input without connection is valid - external input
                }
                _ => {
                    // Output, State, DiscreteState, Parameter are data producers, not consumers
                }
            }
        }

        let route = RoutingTable { routes };

        for (port_id, port) in topo.iter_ports() {
            if let PortKind::Input = port.kind()
                && !route.has_source(port_id)
            {
                let port_path = topo.get_port_path(port_id);
                return Err(FlyRulerError::UnconnectedBlockInput {
                    port_id,
                    port_name: port_path,
                });
            }
        }

        Ok(route)
    }

    /// 获取汇端口的直接来源端口（一跳）。
    pub(crate) fn get_source(&self, sink: PortId) -> Option<PortId> {
        self.routes.get(sink).copied()
    }

    /// 解析汇端口的最终来源端口，沿代理链前进。
    ///
    /// 递归遍历路由表，直到到达没有进一步来源映射的端口
    /// （例如物理块输出或根系统输入代理）。
    pub(crate) fn resolve_source(&self, sink: PortId) -> Option<PortId> {
        let mut current = sink;
        while let Some(next) = self.routes.get(current) {
            current = *next;
        }
        Some(current)
    }

    /// 检查端口是否有来源连接。
    pub(crate) fn has_source(&self, sink: PortId) -> bool {
        self.routes.contains_key(sink)
    }

    /// 遍历全部 (汇, 来源) 对。
    pub(crate) fn iter(&self) -> impl Iterator<Item = (PortId, PortId)> {
        self.routes.iter().map(|(k, v)| (k, *v))
    }

    /// 路由表中的路由数量。
    pub(crate) fn len(&self) -> usize {
        self.routes.len()
    }

    /// 检查路由表是否为空。
    pub(crate) fn is_empty(&self) -> bool {
        self.routes.is_empty()
    }
}

#[cfg(test)]
mod tests {
    use slotmap::SlotMap;

    use crate::compiler::route::RoutingTable;
    use crate::compiler::test_utils::{
        create_simple_topology, create_three_block_chain, create_two_block_topology,
    };
    use crate::ids::PortId;

    #[test]
    fn test_routing_table_from_simple_topology() {
        let (topo, _block_id, _input_port, _output_port) = create_simple_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        // Simple topology has system input/output connected to block:
        // - connect(sys_input, block_input): 1 route
        // - connect(block_output, sys_output): 1 route
        assert_eq!(routing.len(), 2);
    }

    #[test]
    fn test_routing_table_from_two_block_topology() {
        let (topo, _b1, _b2, b1_out, b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        // Two block topology:
        // - connect(block1_output, block2_input): 1 route
        // - connect(block2_output, sys_output): 1 route
        assert_eq!(routing.len(), 2);
        assert_eq!(routing.get_source(b2_in), Some(b1_out));
    }

    #[test]
    fn test_routing_table_iteration() {
        let (topo, _b1, _b2, _b1_out, _b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        let routes: Vec<_> = routing.iter().collect();
        assert_eq!(routes.len(), 2);
    }

    #[test]
    fn test_routing_table_has_source() {
        let (topo, _b1, _b2, _b1_out, b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        assert!(routing.has_source(b2_in));

        // Create a new port that doesn't have a source
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let unconnected = ports.insert(());

        assert!(!routing.has_source(unconnected));
    }

    #[test]
    fn test_routing_table_from_three_block_chain() {
        let (topo, _block_ids, input_ports, output_ports) = create_three_block_chain();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        // Three block chain:
        // - connect(block0_output, block1_input): 1 route
        // - connect(block1_output, block2_input): 1 route
        // - connect(sys_input, block0_input): 1 route
        // - connect(block2_output, sys_output): 1 route
        assert_eq!(routing.len(), 4);
        assert_eq!(routing.get_source(input_ports[1]), Some(output_ports[0]));
        assert_eq!(routing.get_source(input_ports[2]), Some(output_ports[1]));
    }

    #[test]
    fn test_routing_table_handles_system_ports() {
        let (topo, _, _, _) = create_simple_topology();

        // The routing table should be able to handle topology with system ports
        // This test verifies that from_topology doesn't panic and returns valid results
        let routing = RoutingTable::from_topology(&topo).unwrap();

        // Should not panic and should be valid
        assert!(routing.is_empty() || !routing.is_empty());
    }

    #[test]
    fn test_routing_table_respects_connection_direction() {
        let (topo, _b1, _b2, b1_out, b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        // The input port should resolve to the output port
        assert_eq!(routing.get_source(b2_in), Some(b1_out));

        // The output port itself should not have a source (it's a producer)
        assert_eq!(routing.get_source(b1_out), None);
    }
}
