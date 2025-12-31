//! Routing table for resolving port connections.

use slotmap::SecondaryMap;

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
    /// Create a new empty routing table.
    pub fn new() -> Self {
        Self {
            routes: SecondaryMap::new(),
        }
    }

    /// Build routing table from topology.
    ///
    /// Iterates through all connections and resolves proxy chains to find
    /// the actual source port for each sink port.
    pub fn from_topology(topo: &Topology) -> Result<Self, FlyRulerError> {
        let mut routes = SecondaryMap::new();

        // Iterate through all ports
        for (port_id, _port) in topo.ports.iter() {
            // Get the incoming connection for this port
            if let Ok(Some(source_id)) = topo.get_incoming_connection(port_id) {
                // Resolve the source through any proxy chains
                let resolved_source = topo.resolve_proxy(source_id)?;
                routes.insert(port_id, resolved_source);
            }
        }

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
    pub fn iter(&self) -> impl Iterator<Item = (PortId, PortId)> + '_ {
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
    use super::*;

    #[test]
    fn test_routing_table_new() {
        let rt = RoutingTable::new();
        assert!(rt.is_empty());
        assert_eq!(rt.len(), 0);
    }
}
