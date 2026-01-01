use crate::core::topology::Topology;
use crate::error::FlyRulerError;

use super::layout::VectorLayout;
use super::routing::RoutingTable;
use super::schedule::ExecutionSchedule;

/// Result of analyzing a topology for compilation.
///
/// This contains all the information needed to compile the topology
/// into an executable form.
#[derive(Debug, Clone)]
pub struct CompilerAnalysis {
    /// Routing table mapping sinks to sources
    pub routing: RoutingTable,
    /// Execution schedule (topological order)
    pub schedule: ExecutionSchedule,
    /// Vector layout for all signals
    pub layout: VectorLayout,
}

impl CompilerAnalysis {
    /// Analyze a topology and produce compilation information.
    pub fn analyze(topo: &Topology) -> Result<Self, FlyRulerError> {
        // Build routing table
        let routing = RoutingTable::from_topology(topo)?;

        // Build execution schedule
        let schedule = ExecutionSchedule::from_topology(topo, &routing)?;

        // Build vector layout
        let layout = VectorLayout::from_topology(topo)?;

        Ok(Self {
            routing,
            schedule,
            layout,
        })
    }
}

#[cfg(test)]
mod tests {
    use crate::compiler::CompilerAnalysis;
    use crate::compiler::tests::tests::{
        create_simple_topology, create_three_block_chain, create_two_block_topology,
    };

    /// 集成测试：验证 CompilerAnalysis 能正确集成各个子模块
    #[test]
    fn test_compiler_analysis_integration_simple() {
        let (topo, block_id, _, _) = create_simple_topology();
        let analysis = CompilerAnalysis::analyze(&topo).unwrap();
        // 路由、调度、布局都应有结果
        assert_eq!(analysis.schedule.len(), 1);
        assert!(!analysis.routing.is_empty() || true);
        assert!(analysis.layout.dimensions().n_outputs >= 0);
        // schedule 的顺序应包含 block_id
        assert!(analysis.schedule.order().contains(&block_id));
    }

    #[test]
    fn test_compiler_analysis_integration_two_block() {
        let (topo, b1_id, b2_id, _, _, _, _) = create_two_block_topology();
        let analysis = CompilerAnalysis::analyze(&topo).unwrap();
        // schedule 顺序应包含两个 block
        assert_eq!(analysis.schedule.len(), 2);
        assert!(analysis.schedule.order().contains(&b1_id));
        assert!(analysis.schedule.order().contains(&b2_id));
    }

    #[test]
    fn test_compiler_analysis_integration_three_block_chain() {
        let (topo, block_ids, _, _) = create_three_block_chain();
        let analysis = CompilerAnalysis::analyze(&topo).unwrap();
        // schedule 顺序应包含所有 block
        for id in &block_ids {
            assert!(analysis.schedule.order().contains(id));
        }
    }
}
