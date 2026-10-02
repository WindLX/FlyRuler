---
id: IM-60
kind: work
group: std
title: 厘清作动器initial_position与状态初始化职责
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

讨论 SimpleActuatorConfig.initial_position 的有效职责与状态初值契约：当前公开配置会保存该值为参数（expose_params=True），但运行函数不把它自动写入 position。明确应保留手动初始化、删除无效参数还是设计统一状态默认值能力，避免误导用户。本轮不改状态初始化架构。

## 验收

在保持调用者拥有状态向量的运行模型下，确认一致的配置/参数/状态初始化语义；同步实现、中文接口说明、模型调用、运行包默认值与回归。任何新自动初始化能力须另行确认。

## 当前下一步

33个生产Block及工厂/初始化helper的只读核对完成，std三处初值缺陷已动态核实。与用户讨论统一状态默认值契约或继续显式初始化并清理无效字段的取舍；GTM无效配置、派生缓存及eVTOL预留字段分别分类，未修改实现。

## 进展

源码证据：packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py，仅声明 initial_position 参数，没有读取它来驱动状态；构造 position 时没有初值绑定。新 examples/std/discrete.py 采用手动初始化，并分别检查配置、参数默认值与状态值。文档说明及 docstring 的初始化含义需要与最终裁定同步，保留其他AI的并行修改。
源码复核确认：SimpleActuator将initial_position声明为参数，但position状态没有初值绑定，动力学与约束不读取该参数；expose_params=False时配置值也未进入状态或表达式。VariableView.build对没有默认值的状态填零，不能从同名参数推断初态。Memory.initial_value同样声明为未用于mem初始化的参数。正在与用户讨论应保留显式状态初始化并移除无效初值参数，还是统一提供状态默认值契约；未改实现或扩大架构。
用户要求查看所有Block是否存在同类问题，已扩展只读审计：生产定义库存为std17（含GroundContact内部参数块）及官方模型16个，另核查建模脚手架1个；示例/测试演示定义分开，不以简单未引用计数判定参数无效。gpt-6-luna分别调查std、quad/GTM、F16/eVTOL，协调者汇总；不修改用户源码。cache-off实测SimpleActuator配置初值0.4时两种expose_params分支均x.build=[0]、输出[0]；expose_params=True时把initial_position参数改0.9后xdot与y不变。
全量结果已整理到“全量Block审计”；33个生产Block+1脚手架完成核对，发现3处std死初值参数及eVTOL受影响调用，模型配置问题与有效外部初态helper已分别说明。

## 历史进展

关联 IM-24，属于现行公开配置职责的真实待裁定问题，不在本轮重新重构 core 的范围内。

## 全量Block审计

本轮只读审计覆盖：std 17 个生产 @fr.block（包含 GroundContact 内部参数块）、Quad 5 个、GTM 5 个、F16 6 个，共 33 个；eVTOL 没有自定义 @fr.block，另检查它的工厂和 system 装配。建模脚手架还有 1 个 Propulsion Block，两个配置字段均进入力输出/状态方程。RL 与独立 SDK 的生产 Python 源未发现 FlyRuler Block 定义。示例/测试中的演示 Block 不混入生产库存。

### 已确认初值缺陷（cache-off 动态核实）

| Block | 未生效字段 | 事实与证据 |
| --- | --- | --- |
| SimpleActuator | cfg.initial_position / p.initial_position | position状态无初值绑定，参数未进入方程；expose_params=False也不使用配置初值。simple.py:78、93–97、124–134。配置初值0.4时x.build仍0；参数改0.9后xdot/y不变。 |
| Delay | p.initial_value | 参数未进入buffer、输出或next_step。delay.py:60–70。p设7且xd按默认构造，输出与下一缓冲区仍为0（输入0）。 |
| Memory | p.initial_value | 参数未进入mem、output或next_step。memory.py:53–61。p设7且xd按默认构造，输出仍0；下一状态只取当前输入。 |

三者说明存在“提供初值”或“初始位置”的表述，但真正初态由调用者的x/xd向量确定。eVTOLActuator工厂向SimpleActuator传入[thrust_cmd_limit_bottom,0,0,0]且expose_params=False，该传值也不会初始化状态；它是既有缺陷的消费者，不能把工厂docstring当成有效初始化的证据（models/fr_evtol/src/fr_evtol/blocks/actuator.py:24–39）。

### 其余 std Block 的消费链

BoundedIntegrator的upper/lower用于状态约束；Derivative的tau用于导数；StateSpace、TransferFunction、ZeroPole的参数经矩阵与规范型进入dx/y；ConstantGravity与WGS84Gravity的质量/重力参数及外部质量开关进入力或effects；GroundContactPoint的接触点、刚度阻尼、摩擦与开关进入力/力矩，内部_ground_plane_parameters经输出传递ground_down；两种RigidBody6DOF的质量/惯量、外部参数与geodetic分支进入动力学或地理输出；WindShear的expose_params两分支均进入切变，SteadyWind切变开关生效，Dryden的暴露开关、风速、尺度与翼展经滤波/资源插值进入输出。未发现额外同类死初值参数；这不表示这些块会自动初始化姿态或其他状态，调用者仍须显式建立有效状态。

### 官方模型逐块结论

Quad：QuadRotorMotor的指令/PWM表/限幅/时间常数进入转速动力学；QuadRotorAerodynamics的推力/阻力/力矩扰动进入载荷；MassProperties的质量/惯量扰动进入输出；QuadSensor的flat_std进入噪声映射；ExternalWind为输入到输出坐标变换。公开build_initial_state实际读取initial_rpm并构造状态，属于有效的外部初始化入口。

GTM：Mass的重量/惯量扰动生效；Engine配置经_engine_loads进入载荷；Aero的四组系数参数、资源表、模式和Aircraft几何进入气动力；WindParams经输出向风子系统转发参数，不是死参数；Sensor的bias/scale/noise_std进入测量。build_initial_state明确不读取cfg并使用固定初态，这是当前helper契约，不是某个初值字段被丢失。

F16：F16Aero的资源表、atmosphere、alpha/beta限制、参考几何和六个系数扰动进入载荷/观测；LeadingEdgeFlap两个状态进入滤波/执行机构方程并由build_initial_state初始化；F16WindParameters经输出转发到稳态风/Dryden；F16Mass的扰动惯量重新求逆并输出到刚体；F16Propulsion的推力扰动进入力；F16Sensor的23通道尺度进入噪声映射。公开build_initial_state实际消费cfg.initial，因此不是无效初值配置。build_input缺省使用模块默认控制，自定义控制需显式传入，属于现行函数契约。

### 另行区分的配置问题

- GTM WindConfig.noise_sample_time（config.py:545）在模型与噪声调用链未发现消费者；当前外部输入/调度没有读取这份配置。需要决定它应属于输入生成器配置、仅作元数据还是移除。
- GTM AeroForceMomentConfig的Sref/b/Cbar/arm_x/y/z（config.py:408–425）被填充但不用于气动计算；计算实际读取cfg.aircraft几何（blocks/aero.py:396–403）。不能声称修改force_moment会改变载荷。
- Quad和F16的配置inertia_inv是未被生产模型读取的标称派生缓存；Mass块按受扰动惯量重新求逆并输出。这是冗余配置，不等同于惯量数值算法错误。
- eVTOL顶层initial只有测试私有helper/调用方手动消费，没有公开生产初态helper。推进常量与alpha/beta限制目前未消费，但源码明确推进/气动力未接齐，归IM-15既有未完成范围，不按同类死参数贸然删除。

### 审计限制与待讨论方向

std三处初值问题有cache-off运行探针；模型结论基于生产源码、调用链与既有测试路径静态核对，没有重新运行完整模型回归。没有修改源码、文档或用户region标记。

待用户选择：继续要求外部显式初始化并清理误导/无效初值参数，或者让state/dstate统一携带默认初态元数据，由x/xd.build在构造向量时应用且允许显式覆盖。后者不增加有状态运行会话，也不能让运行中的参数修改隐式重置状态；具体接口、存储与下游迁移需在方向确认后设计。
