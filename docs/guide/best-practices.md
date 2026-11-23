# 工程最佳实践

掌握声明、编译、运行与记录的基本接口后，在实际飞行器建模与控制工程中，遵循以下结构化模式可以显著减少重复代码并避免常见数值陷阱。

## 1. 模块化拆分飞行器系统

大型飞行器通常包含气动、推进、执行机构、传感器与六自由度刚体等子系统。建议按**“物理职责单一的 Block + 层级组装的 System”**组织代码：

- **每个 `@fr.block` 只管一件事**：例如 `AeroBlock` 仅根据马赫数、迎角与舵偏输出气动力/力矩；`MotorBlock` 仅负责一阶延迟；`RigidBody6DOFMatrix` 负责运动学与动力学积分。
- **在 `@fr.system` 中完成坐标与单位对齐**：把单位换算与坐标系旋转（如 `libs.coordinates.body_to_ned`）放在连接处，并统一在顶层 `fr.export(...)` 暴露关注的输出，便于 `fr-graph` 清晰展示子系统边界。
- **使用 `.Config` 透传配置**：为带参数的子系统定义 Pydantic 配置类（`@fr.system(config=ConfigType)`），避免将散落的全局变量写进模型声明函数。

## 2. 闭环控制与线性化设计流

FlyRuler 支持在同一套模型上完成“非线性建模 → 配平 → 线性化 → 控制器综合 → 闭环验证”全流程：

```mermaid
flowchart LR
  plant["非线性飞行器模型<br/>targets.casadi"] --> trim["TrimSolver<br/>求解稳态工作点"]
  trim --> lin["LinearizationSolver<br/>提取 A, B, C, D"]
  lin --> design["lqr / c2d<br/>综合离散控制器"]
  design --> cl["离散 StateSpace 块<br/>接回闭环系统"]
  cl --> verify["fr-graph / Plot<br/>核对拓扑与阶跃响应"]
```

1. 先用 `target=targets.casadi` 编译被控对象，调用 [`TrimSolver`](/guide/analysis/trim-linearize) 求稳态工作点。
2. 用 [`LinearizationSolver`](/guide/analysis/trim-linearize) 在该工作点提取 `(A, B, C, D)`。
3. 使用 [`fly_ruler_std.libs.linear_system`](/guide/analysis/linear-systems) 的 `lqr` / `place` 与 `c2d` 得到离散控制器矩阵 `(Ad, Bd, Cd, Dd)`。
4. 将离散矩阵填入 `fly_ruler_std.blocks.discrete.StateSpace`，与被控对象组装为闭环系统，编译后用 `fr-graph` 检查反馈连线，再用 `Plot` 比较闭环响应。

## 3. 跨后端交叉验证策略

多后端编译是检验模型数值正确性的高效手段：

- **日常开发优先用 `targets.numpy`**：编译零外部工具链开销，迭代最快。
- **严格比对时显式开启 JAX `x64`**：JAX 默认使用 `float32`，在做跨后端高精度对拍前，务必在首次导入 `jax` 前按[选择数值后端](/guide/concepts/compilation)开启 `enable_x64=True`。
- **对混合系统做逐拍断言**：仅比对末态连续状态容易遗漏离散输出错位一拍的问题。建议用 `model.to_numpy(...)` 转换结果后，对每一步的 `x_next`、`xd_next` 与 `y` 逐拍比对（参考[混合系统实作](/examples/hybrid-system)）。

## 4. 编译缓存与运行性能优化

- **启用持久缓存**：在 `OperationContext(store=Path("build/flyruler"), cache="reuse")` 下，声明与选项未变时直接复用已有产物，避免重复代码生成。
- **保持依赖裁切开启**：默认的 `CompileOptions(prune_unused=True)` 保留公开结果依赖的计算；已声明的 effect 也是公开结果。若部署时不消费诊断，先在[声明时关闭 effect](/guide/delivery/compile-options#关闭诊断出口)。
- **按需选用纯观测入口**：仅需要采集端点输出或绘图时，调用 `model.observe_fn` 而非 `continuous_fn`，跳过无关动力学计算。
- **大批量扫描使用 `NativeBatchTarget` 或 `JaxVectorizedEnv`**：多条同构轨迹并行时优先选择批量视图，在纯计算区自动释放 GIL 或利用向量化加速。

## 下一步

- [示例中心](/examples/)：查看四旋翼、GTM、F-16 与数据记录的完整实战案例
- [设置编译选项](/guide/delivery/compile-options)：深入了解 `CasadiOptions` 与 `OptimizationReport`
- [声明与编译排障](/guide/diagnostics/modeling)：遇到编译或运行期异常时的快速定位指南
