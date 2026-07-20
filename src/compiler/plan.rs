use crate::model::Dimension;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

use crate::compiler::layout::VectorLayout;
use crate::compiler::route::RoutingTable;
use crate::compiler::schedule::ExecutionSchedule;
use crate::error::{FlyRulerError, FlyRulerResult};
use crate::ids::{BlockId, PortId};
use crate::ir::interface::BlockInterface;
use crate::model::OutputSource;
use crate::model::Topology;
use crate::model::entity::PortOwner;

/// 系统输出路由类型: (output_port_id, source_port_id or None)
pub type OutputRoutes = Vec<(PortId, Option<PortId>)>;

/// 切片计划
///
/// 描述如何将平坦向量切片为命名的信号，或将命名信号打包为平坦向量。
/// 每个切片由 (start, dim, key) 三元组组成，其中 key 是形如 "block_name.port_name" 的字符串。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct SlicePlan {
    /// 切片列表: [(start_offset, dimension, key_name)]
    /// 已按 start_offset 排序
    slices: Vec<(usize, Dimension, String)>,
    /// 总大小
    total_size: usize,
}

impl SlicePlan {
    /// 创建新的空切片计划
    pub(crate) fn new() -> Self {
        Self::default()
    }

    /// 添加一个切片
    pub(crate) fn add(&mut self, start: usize, dim: Dimension, key: impl Into<String>) {
        self.slices.push((start, dim, key.into()));
        let end = start + dim.num_elements();
        if end > self.total_size {
            self.total_size = end;
        }
    }

    /// 按 start offset 排序
    pub(crate) fn sort(&mut self) {
        self.slices.sort_by_key(|(start, _, _)| *start);
    }

    /// 获取所有切片的 key 列表
    pub(crate) fn keys(&self) -> Vec<&str> {
        self.slices.iter().map(|(_, _, key)| key.as_str()).collect()
    }

    /// 迭代所有切片 (包含 Dimension)
    pub(crate) fn iter(&self) -> impl Iterator<Item = (usize, Dimension, &str)> {
        self.slices
            .iter()
            .map(|(start, dim, key)| (*start, *dim, key.as_str()))
    }

    /// 总大小
    pub(crate) fn total_size(&self) -> usize {
        self.total_size
    }

    /// 切片数量
    pub(crate) fn len(&self) -> usize {
        self.slices.len()
    }

    /// 是否为空
    pub(crate) fn is_empty(&self) -> bool {
        self.slices.is_empty()
    }
}

/// Block 执行上下文
///
/// 包含执行单个 Block 所需的所有预计算信息。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BlockContext {
    /// Block ID
    pub block_id: BlockId,
    /// Block 名称
    pub block_name: String,

    /// Block 在 IR 中的路径（如 "Root.block_name"）
    pub block_path: String,

    /// 输入路由: [(input_port_name, source_port_id)]
    pub input_routes: Vec<(String, PortId)>,

    /// 连续状态切片: [(state_name, start_in_x, dim)]
    pub state_slices: Vec<(String, usize, Dimension)>,

    /// 离散状态切片: [(dstate_name, start_in_xd, dim)]
    pub discrete_state_slices: Vec<(String, usize, Dimension)>,

    /// 参数切片: [(param_name, start_in_p, dim)]
    pub param_slices: Vec<(String, usize, Dimension)>,

    /// 输出端口: [(output_name, port_id)]
    pub output_ports: Vec<(String, PortId)>,

    /// 连续状态 name → PortId 映射（用于 xdot_bus 组装）
    pub state_port_ids: Vec<(String, PortId)>,

    /// 离散状态 name → PortId 映射（用于 xd_next_bus 组装）
    pub dstate_port_ids: Vec<(String, PortId)>,

    /// 输出 source 分类: {output_name → "state" | "input"}
    pub output_sources: std::collections::HashMap<String, String>,
}

impl BlockContext {
    /// 从 Topology 构建 Block 上下文
    pub(crate) fn from_topology(
        topo: &Topology,
        block_id: BlockId,
        routing: &RoutingTable,
        layout: &VectorLayout,
        output_sources: Option<&std::collections::HashMap<String, String>>,
    ) -> FlyRulerResult<Self> {
        let block = topo.get_block_data(block_id)?;
        let block_name = block.name().to_string();
        let block_path = topo.get_block_path(block_id);

        // 收集输入路由（通过 RoutingTable 解析完整代理链）
        let mut input_routes = Vec::new();
        for &input_port_id in block.iter_inputs() {
            let port = topo.get_port_data(input_port_id)?;
            let port_name = port.name().to_string();
            let source_port_id =
                routing
                    .resolve_source(input_port_id)
                    .ok_or_else(|| FlyRulerError::Internal {
                        message: format!(
                            "Routing resolved to None for input port {:?} in block '{}'",
                            input_port_id, block_path
                        ),
                    })?;
            input_routes.push((port_name, source_port_id));
        }

        // 收集连续状态切片 + PortId 映射
        let mut state_slices = Vec::new();
        let mut state_port_ids = Vec::new();
        for &state_port_id in block.iter_continuous_states() {
            let port = topo.get_port_data(state_port_id)?;
            let port_name = port.name().to_string();
            if let Some((start, dim)) = layout.continuous_states.get_layout(state_port_id) {
                state_slices.push((port_name.clone(), start, dim));
                state_port_ids.push((port_name, state_port_id));
            }
        }

        // 收集离散状态切片 + PortId 映射
        let mut discrete_state_slices = Vec::new();
        let mut dstate_port_ids = Vec::new();
        for &dstate_port_id in block.iter_discrete_states() {
            let port = topo.get_port_data(dstate_port_id)?;
            let port_name = port.name().to_string();
            if let Some((start, dim)) = layout.discrete_states.get_layout(dstate_port_id) {
                discrete_state_slices.push((port_name.clone(), start, dim));
                dstate_port_ids.push((port_name, dstate_port_id));
            }
        }

        // 收集参数切片
        let mut param_slices = Vec::new();
        for &param_port_id in block.iter_parameters() {
            let port = topo.get_port_data(param_port_id)?;
            let port_name = port.name().to_string();
            if let Some((start, dim)) = layout.parameters.get_layout(param_port_id) {
                param_slices.push((port_name, start, dim));
            }
        }

        // 收集输出端口
        let mut output_ports = Vec::new();
        for &output_port_id in block.iter_outputs() {
            let port = topo.get_port_data(output_port_id)?;
            let port_name = port.name().to_string();
            output_ports.push((port_name, output_port_id));
        }

        let output_sources = output_sources.cloned().unwrap_or_default();

        Ok(Self {
            block_id,
            block_name,
            block_path,
            input_routes,
            state_slices,
            discrete_state_slices,
            param_slices,
            output_ports,
            state_port_ids,
            dstate_port_ids,
            output_sources,
        })
    }
}

/// 执行计划
///
/// 包含执行整个系统所需的所有预计算信息。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ExecutionPlan {
    /// Block 执行上下文列表（按执行顺序）
    pub contexts: Vec<BlockContext>,

    /// 连续状态切片计划 (用于 unflatten/flatten x)
    pub continuous_states_plan: SlicePlan,

    /// 连续状态切空间速度切片计划 (用于 flatten xdot)
    pub continuous_tangents_plan: SlicePlan,

    /// 离散状态切片计划 (用于 unflatten/flatten xd)
    pub discrete_states_plan: SlicePlan,

    /// 参数切片计划 (用于 unflatten/flatten p)
    pub parameters_plan: SlicePlan,

    /// 系统输入切片计划 (用于 unflatten u)
    /// key 是暴露的端口名称
    pub inputs_plan: SlicePlan,

    /// 系统输出切片计划 (用于 flatten y)
    /// key 是暴露的端口名称
    pub outputs_plan: SlicePlan,

    /// 系统输入 PortId 列表: [(port_name, port_id)]
    /// 用于将系统输入注入到 signal_bus
    pub input_port_ids: Vec<(String, PortId)>,

    /// 系统输出路由: [(output_port_id, source_port_id)]
    /// source_port_id 是解析后的实际数据源
    pub output_routes: Vec<(PortId, Option<PortId>)>,
}

impl ExecutionPlan {
    /// 从已分析的编译器结果构建执行计划
    pub(crate) fn from_analysis(
        topo: &Topology,
        routing: &RoutingTable,
        schedule: &ExecutionSchedule,
        layout: &VectorLayout,
        block_interfaces: Option<&HashMap<String, BlockInterface>>,
    ) -> FlyRulerResult<Self> {
        // 构建 Block 上下文列表
        let mut contexts = Vec::new();
        for block_id in schedule.order() {
            let block_path = topo.get_block_path(*block_id);
            let output_sources = block_interfaces.and_then(|ifaces| {
                ifaces.get(&block_path).map(|iface| {
                    iface
                        .outputs
                        .iter()
                        .map(|(name, spec)| {
                            let source = match spec.source {
                                OutputSource::State => "state",
                                OutputSource::Input => "input",
                            };
                            (name.clone(), source.to_string())
                        })
                        .collect()
                })
            });
            let ctx = BlockContext::from_topology(
                topo,
                *block_id,
                routing,
                layout,
                output_sources.as_ref(),
            )?;
            contexts.push(ctx);
        }

        // 构建连续状态切片计划
        let continuous_states_plan =
            Self::build_block_port_plan(topo, layout.continuous_states.iter())?;

        // 构建连续状态切空间速度切片计划
        let continuous_tangents_plan =
            Self::build_block_port_plan(topo, layout.continuous_tangents.iter())?;

        // 构建离散状态切片计划
        let discrete_states_plan =
            Self::build_block_port_plan(topo, layout.discrete_states.iter())?;

        // 构建参数切片计划
        let parameters_plan = Self::build_block_port_plan(topo, layout.parameters.iter())?;

        // 构建系统输入切片计划
        let (inputs_plan, input_port_ids) = Self::build_system_input_plan(topo, layout)?;

        // 构建系统输出切片计划和路由
        let (outputs_plan, output_routes) = Self::build_system_output_plan(topo, layout, routing)?;

        Ok(Self {
            contexts,
            continuous_states_plan,
            continuous_tangents_plan,
            discrete_states_plan,
            parameters_plan,
            inputs_plan,
            outputs_plan,
            input_port_ids,
            output_routes,
        })
    }

    /// 构建 Block 端口的切片计划
    fn build_block_port_plan(
        topo: &Topology,
        ports_iter: impl Iterator<Item = (PortId, usize, Dimension)>,
    ) -> FlyRulerResult<SlicePlan> {
        let mut plan = SlicePlan::new();

        for (port_id, start, dim) in ports_iter {
            let port = topo.get_port_data(port_id)?;

            if let PortOwner::System(_) = port.owner() {
                continue; // 跳过系统端口
            }

            let port_path = topo.get_port_path(port_id);
            plan.add(start, dim, port_path);
        }

        plan.sort();
        Ok(plan)
    }

    /// 构建系统输入切片计划
    fn build_system_input_plan(
        topo: &Topology,
        layout: &VectorLayout,
    ) -> FlyRulerResult<(SlicePlan, Vec<(String, PortId)>)> {
        let mut plan = SlicePlan::new();
        let mut port_ids = Vec::new();

        let root = topo.get_root_system()?;

        let mut root_inputs: Vec<_> = root.iter_inputs().collect();
        root_inputs.sort_by(|(left_name, _), (right_name, _)| left_name.cmp(right_name));

        for (_name, &port_id) in root_inputs {
            if let Some((start, dim)) = layout.inputs.get_layout(port_id) {
                let port_path = topo.get_port_path(port_id);
                plan.add(start, dim, port_path.clone());
                port_ids.push((port_path, port_id));
            }
        }

        plan.sort();
        Ok((plan, port_ids))
    }

    /// 构建系统输出切片计划和路由
    fn build_system_output_plan(
        topo: &Topology,
        layout: &VectorLayout,
        routing: &RoutingTable,
    ) -> FlyRulerResult<(SlicePlan, OutputRoutes)> {
        let mut plan = SlicePlan::new();
        let mut routes = Vec::new();

        let root = topo.get_root_system()?;

        let mut root_outputs: Vec<_> = root.iter_outputs().collect();
        root_outputs.sort_by(|(left_name, _), (right_name, _)| left_name.cmp(right_name));

        for (_name, &port_id) in root_outputs {
            if let Some((start, dim)) = layout.outputs.get_layout(port_id) {
                let port_path = topo.get_port_path(port_id);
                plan.add(start, dim, port_path.clone());
                let source_port_id = routing.get_source(port_id);
                routes.push((port_id, source_port_id));
            }
        }

        plan.sort();
        Ok((plan, routes))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::compiler::layout::VectorLayout;
    use crate::compiler::route::RoutingTable;
    use crate::compiler::schedule::ExecutionSchedule;
    use crate::compiler::test_utils::{create_simple_topology, create_two_block_topology};
    use crate::model::Topology;

    #[test]
    fn test_slice_plan_basic() {
        let mut plan = SlicePlan::new();
        plan.add(0, Dimension::Vector(3), "block1.x");
        plan.add(3, Dimension::Vector(2), "block2.y");

        assert_eq!(plan.len(), 2);
        assert_eq!(plan.total_size(), 5);

        let slices: Vec<_> = plan.iter().collect();
        assert_eq!(slices[0], (0, Dimension::Vector(3), "block1.x"));
        assert_eq!(slices[1], (3, Dimension::Vector(2), "block2.y"));
    }

    #[test]
    fn test_slice_plan_sort() {
        let mut plan = SlicePlan::new();
        plan.add(5, Dimension::Vector(2), "second");
        plan.add(0, Dimension::Vector(3), "first");
        plan.add(3, Dimension::Vector(2), "middle");
        plan.sort();

        let slices: Vec<_> = plan.iter().collect();
        assert_eq!(slices[0].0, 0);
        assert_eq!(slices[1].0, 3);
        assert_eq!(slices[2].0, 5);
    }

    #[test]
    fn test_block_context_from_simple_topology() {
        let (topo, block_id, _input_port, _output_port) = create_simple_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();
        let layout = VectorLayout::from_topology(&topo).unwrap();

        let ctx = BlockContext::from_topology(&topo, block_id, &routing, &layout, None).unwrap();

        assert_eq!(ctx.block_id, block_id);
        assert_eq!(ctx.block_name, "TestBlock");
        // TestBlock has 1 input and 1 output
        assert_eq!(ctx.input_routes.len(), 1);
        assert_eq!(ctx.output_ports.len(), 1);
    }

    #[test]
    fn test_execution_plan_from_two_block_topology() {
        let (topo, b1_id, b2_id, _b1_out, _b2_in, _b2_out, _) = create_two_block_topology();

        // Block1's output is input-dependent, creating a dependency edge.
        let routing = RoutingTable::from_topology(&topo).unwrap();
        let layout = VectorLayout::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        let plan = ExecutionPlan::from_analysis(&topo, &routing, &schedule, &layout, None).unwrap();

        // Two blocks in execution order
        assert_eq!(plan.contexts.len(), 2);

        // With input-dependent output, Block1 should execute before Block2
        assert_eq!(plan.contexts[0].block_name, "Block1");
        assert_eq!(plan.contexts[0].block_id, b1_id);
        assert_eq!(plan.contexts[1].block_name, "Block2");
        assert_eq!(plan.contexts[1].block_id, b2_id);
    }

    #[test]
    fn test_slice_plan_empty() {
        let plan = SlicePlan::new();
        assert_eq!(plan.len(), 0);
        assert_eq!(plan.total_size(), 0);
        assert!(plan.is_empty());
    }

    #[test]
    fn test_slice_plan_single_entry() {
        let mut plan = SlicePlan::new();
        plan.add(0, Dimension::Vector(10), "single_key");

        assert_eq!(plan.len(), 1);
        assert_eq!(plan.total_size(), 10);
        assert!(!plan.is_empty());

        let slices: Vec<_> = plan.iter().collect();
        assert_eq!(slices[0], (0, Dimension::Vector(10), "single_key"));
    }

    #[test]
    fn test_slice_plan_non_contiguous() {
        let mut plan = SlicePlan::new();
        // Add slices with gaps
        plan.add(0, Dimension::Vector(3), "first");
        plan.add(10, Dimension::Vector(5), "second"); // gap between 3 and 10
        plan.sort();

        assert_eq!(plan.len(), 2);
        // Total size is max(start + size) = 10 + 5 = 15
        assert_eq!(plan.total_size(), 15);
    }

    #[test]
    fn test_block_context_empty_topology() {
        let topo = Topology::new();
        let routing = RoutingTable::from_topology(&topo).unwrap();
        let layout = VectorLayout::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        let plan = ExecutionPlan::from_analysis(&topo, &routing, &schedule, &layout, None).unwrap();

        // Empty topology should have no contexts
        assert_eq!(plan.contexts.len(), 0);
    }

    #[test]
    fn test_execution_plan_slice_plans_consistency() {
        let (topo, _block_id, _input_port, _output_port) = create_simple_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();
        let layout = VectorLayout::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        let plan = ExecutionPlan::from_analysis(&topo, &routing, &schedule, &layout, None).unwrap();

        // Verify slice plan sizes match layout dimensions
        let dims = layout.dimensions();
        assert_eq!(
            plan.continuous_states_plan.total_size(),
            dims.n_continuous_states
        );
        assert_eq!(
            plan.continuous_tangents_plan.total_size(),
            layout.continuous_tangents.total_size()
        );
        assert_eq!(
            plan.discrete_states_plan.total_size(),
            dims.n_discrete_states
        );
        assert_eq!(plan.parameters_plan.total_size(), dims.n_parameters);
        assert_eq!(plan.inputs_plan.total_size(), dims.n_inputs);
        assert_eq!(plan.outputs_plan.total_size(), dims.n_outputs);
    }

    #[test]
    fn test_block_context_input_routes() {
        let (topo, _b1_id, b2_id, b1_out, _b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();
        let layout = VectorLayout::from_topology(&topo).unwrap();

        let ctx = BlockContext::from_topology(&topo, b2_id, &routing, &layout, None).unwrap();

        // Block2 has one input connected to Block1's output
        assert_eq!(ctx.input_routes.len(), 1);
        assert_eq!(ctx.input_routes[0].0, "input");
        assert_eq!(ctx.input_routes[0].1, b1_out);
    }
}
