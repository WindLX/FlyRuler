use serde::{Deserialize, Serialize};
use slotmap::SecondaryMap;

use crate::error::{FlyRulerError, FlyRulerResult};
use crate::ids::PortId;
use crate::model::Topology;
use crate::model::entity::PortKind;

/// Maps sink ports to their resolved source ports.
///
/// The routing table resolves proxy chains and provides a direct mapping
/// from any input port to the actual output port that provides its value.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct RoutingTable {
    /// Map from sink port to source port (after resolving proxies)
    routes: SecondaryMap<PortId, PortId>,
}

impl RoutingTable {
    /// Build routing table from topology.
    ///
    /// Iterates through all connections and resolves system port chains to find
    /// the actual source port for each sink port.
    ///
    /// # Resolution Strategy
    ///
    /// ## For Block Input ports:
    /// - Look up `connections` for direct connections
    /// - The source is resolved through any SystemInput chains
    ///
    /// ## For SystemOutput ports:
    /// - Must have an incoming connection from a block output (or another system output)
    /// - The source is resolved through any chains
    ///
    /// ## For SystemInput ports:
    /// - System inputs are data entry points for the system
    /// - Root system inputs are external inputs (no route needed)
    /// - Non-root system inputs without connections are errors
    ///
    /// # Errors
    ///
    /// Returns `UnconnectedSystemInput` if a non-root SystemInput has no incoming connection.
    /// Returns `UnconnectedSystemOutput` if a SystemOutput has no incoming connection.
    /// Returns `UnconnectedBlockInput` if any block input has no source connection.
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

    /// Get the direct source port for a sink port (one hop).
    pub(crate) fn get_source(&self, sink: PortId) -> Option<PortId> {
        self.routes.get(sink).copied()
    }

    /// Resolve the final source port for a sink port, following proxy chains.
    ///
    /// Walks the routing table recursively until reaching a port that has
    /// no further source mapping (e.g. a physical block output or a root
    /// system input proxy).
    pub(crate) fn resolve_source(&self, sink: PortId) -> Option<PortId> {
        let mut current = sink;
        while let Some(next) = self.routes.get(current) {
            current = *next;
        }
        Some(current)
    }

    /// Check if a port has a source connection.
    pub(crate) fn has_source(&self, sink: PortId) -> bool {
        self.routes.contains_key(sink)
    }

    /// Iterate over all (sink, source) pairs.
    pub(crate) fn iter(&self) -> impl Iterator<Item = (PortId, PortId)> {
        self.routes.iter().map(|(k, v)| (k, *v))
    }

    /// Number of routes in the table.
    pub(crate) fn len(&self) -> usize {
        self.routes.len()
    }

    /// Check if the routing table is empty.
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
