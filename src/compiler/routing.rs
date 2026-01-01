use slotmap::SecondaryMap;

use crate::core::entity::PortKind;
use crate::core::ids::PortId;
use crate::core::topology::Topology;
use crate::error::FlyRulerError;

/// Maps sink ports to their resolved source ports.
///
/// The routing table resolves proxy chains and provides a direct mapping
/// from any input port to the actual output port that provides its value.
#[derive(Debug, Clone, Default)]
pub struct RoutingTable {
    /// Map from sink port to source port (after resolving proxies)
    routes: SecondaryMap<PortId, PortId>,
}

impl RoutingTable {
    /// Build routing table from topology.
    ///
    /// Iterates through all connections and resolves proxy chains to find
    /// the actual source port for each sink port.
    pub fn from_topology(topo: &Topology) -> Result<Self, FlyRulerError> {
        let mut routes = SecondaryMap::new();

        // Iterate through all ports
        topo.iter_ports()
            .filter(|(_, port)| matches!(port.kind(), PortKind::Input | PortKind::SystemProxy(_)))
            .try_for_each(|(port_id, _)| {
                // Get the incoming connection for this port
                if let Some(source_id) = topo.get_incoming_connection(port_id)? {
                    // Resolve the source through any proxy chains
                    let resolved_source = topo.resolve_proxy(source_id)?;
                    routes.insert(port_id, resolved_source);
                }
                Ok::<(), FlyRulerError>(())
            })?;

        Ok(Self { routes })
    }

    /// Get the resolved source port for a sink port.
    pub fn get_source(&self, sink: PortId) -> Option<PortId> {
        self.routes.get(sink).copied()
    }

    /// Check if a port has a source connection.
    pub fn has_source(&self, sink: PortId) -> bool {
        self.routes.contains_key(sink)
    }

    /// Iterate over all (sink, source) pairs.
    pub fn iter(&self) -> impl Iterator<Item = (PortId, PortId)> {
        self.routes.iter().map(|(k, v)| (k, *v))
    }

    /// Number of routes in the table.
    pub fn len(&self) -> usize {
        self.routes.len()
    }

    /// Check if the routing table is empty.
    pub fn is_empty(&self) -> bool {
        self.routes.is_empty()
    }
}

#[cfg(test)]
mod tests {
    use slotmap::SlotMap;

    use crate::compiler::RoutingTable;
    use crate::compiler::tests::tests::{
        create_simple_topology, create_three_block_chain, create_two_block_topology,
    };
    use crate::core::ids::PortId;

    #[test]
    fn test_routing_table_from_simple_topology() {
        let (topo, _block_id, _input_port, _output_port) = create_simple_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        // Simple topology has no connections, so routing table should be empty
        assert_eq!(routing.len(), 0);
    }

    #[test]
    fn test_routing_table_from_two_block_topology() {
        let (topo, _b1, _b2, b1_out, b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        // Should have one route: block2_input -> block1_output
        assert_eq!(routing.len(), 1);
        assert_eq!(routing.get_source(b2_in), Some(b1_out));
    }

    #[test]
    fn test_routing_table_iteration() {
        let (topo, _b1, _b2, b1_out, b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        let routes: Vec<_> = routing.iter().collect();
        assert_eq!(routes.len(), 1);
        assert_eq!(routes[0], (b2_in, b1_out));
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

        // Should have 2 routes: block1_output -> block2_input, block2_output -> block3_input
        assert_eq!(routing.len(), 2);
        assert_eq!(routing.get_source(input_ports[1]), Some(output_ports[0]));
        assert_eq!(routing.get_source(input_ports[2]), Some(output_ports[1]));
    }
}
