---
id: IM-211
kind: work
group: core
title: 优化一维linear求值与静态稀疏系数表置换
status: done
completion_note: 一维原节点直接求值、静态CSC消费预排及上游跨后端/AD/保存加载/文档已交付；2026-10-16由fr_flexop独立仓补齐完整消费验收。同一Plant.advance且两侧复用step.y，旧/新native交替3×3000步均值509.0→292.7us；400个1ms步680状态和96输出最大差均为0。
completion_evidence: packages/fly_ruler/tests/core/test_linear_resource_pipeline.py;packages/fly_ruler/benchmarks/compilation/2026-10-16-linear-preparation.json;models/fr_flexop/docs/lpv-runtime-performance.md;models/fr_flexop/docs/data/im211-flexop-acceptance.json;fr_flexop四后端源/内部调度/native统一步进15项与CasADi缓存恢复/配置2项通过，just check通过。
depends_on:
- IM-125
- IM-205
---

## 目标

优化“静态表查询→矩阵乘法”的运行路径：一维linear直接求原节点多输出表；CasADi把固定通道排列作用于静态表，查询后不再重排整条动态系数。模型作者只声明数学与数据，不选择CSR/CSC、布局或优化开关。

当前公开契约以[[IM-214]]和提交a1eb3b8为准：fr.resource.matrix_table(..., sparse=True)、fr.math.matrix(..., sparse=True)、A@x/A@X/A.T。旧独立稀疏资源与算子已经删除，不恢复旧CSR声明或兼容入口。运行参数和符号矩阵保持动态，不依据默认零值冻结。

2026-10-16用户已授权本会话完成本单上游实现、验收和IM/文档/注释/example更新。不使用subagent，不修改IM-215与fr_flexop，用户已授权本地提交本单改动，不推送。

## 验收

1. 一维linear只调用一个原节点数据插值器，不再使用坐标插值→两个整数节点读取→外层加权；保留非均匀/两节点、多输出、右胞及端胞外推，不复制区间端点或展开数万SX标量。
2. 静态矩阵表的CSC通道在查询前准备，查询后没有整条系数排列；普通通道表、不同矩阵结构、直接矩阵输出及原始载荷顺序不被全局改序。动态参数、动态系数和不匹配表达式保留原语义。
3. NumPy/CasADi/JAX/native值一致；SX/MX Jacobian/JVP/VJP/HVP、非线性q(x)与非零参数更新通过解析oracle及实际生成C核对；保留多维linear混合二/三阶和cubic回归。
4. 原资源语义与实现指纹进入既有artifact身份；保存/加载、新进程恢复、native/C导出及auto/显式Block策略沿既有入口。无新缓存平台，不依赖上次进程的布局缓存。
5. 公开合成数据分别比较直接查表、仅静态预排和组合；记录原始时间系列、真实Release/O3 C调用、CMake构建、工作区、源码/常量规模和各进程峰值RSS。保持原节点、dtype及输入输出，不能用节点数下降代替运行时间。
6. 下游独立验收保持原要求：680状态、96输出（Y21=-delta_z_E）、26节点、30源/端点探针、6内部调度探针/DOP853、调度JVP、1ms演化与400步旧native对拍，并在已复用step.y的实际Plant.advance及3000步基准上比较。由fr_flexop独立仓执行者在获授权后运行，不在上游读写受限资产或改变步长/控制/模型数学。
7. 不新增用户layout、values_order、快路径或后端切换选项。JAX继续稳定jnp/lax静态索引路径，不引入experimental.sparse/BCOO/BCSR/sparsify。

## 责任与范围

上游所有者负责core的一维查表、静态资源消费排列、测试、公开基准、正式文档、API及教学示例。IM-125与IM-205前置已done；统一矩阵接口已由IM-214交付，本单补齐分项运行证据与专门回归，不重复实现旧入口。

不实现通用手写C黑盒、BLAS/额外线程、ROM、ZOH或飞机专用算子，不改积分器、内部调度、物理步长、端口/参数单位。不修改并行IM-215的只读资源部署或IM-217的std状态空间设计。下游FLEXOP生产接线与完整验收由其独立仓负责。

## 已定位的热点与证据

- packages/fly_ruler/python/fly_ruler_core/codegen/casadi/resources.py::build_linear_interpolant：一维分支现已直接调用原节点多输出插值器；多维保留显式权重以保护混合AD。
- packages/fly_ruler/python/fly_ruler_core/codegen/python/resources.py::render_resources与codegen/sparse.py::CscMatrixLayout：初始化时预排静态节点/系数，construct直接接收CSC系数，不在查询后执行values[order]；源payload不回写。
- packages/fly_ruler/tests/core/test_linear_resource_pipeline.py：真实公共声明、不同消费者、非线性调度/参数、SX/MX/生成C及JAX高阶AD、跨后端保存加载、实际图结构。
- packages/fly_ruler/benchmarks/compilation/linear_preparation.py与2026-10-16-linear-preparation.json：固定种子211的18个独立进程分项时序、原始样本、C工作区、构建/存储/RSS。

历史FLEXOP原型：同一完整680阶纯符号、四阶段内部调度，仅直接一维插值＋预排CSC时flow427.8→137.2us、discrete492.2→158.9us、step＋完整观测662.5→220.6us。这是原工单给出的独立原型证据，不计作本轮生产接线或完整飞机实测。

## 方案一：一维linear直接求原节点表

该分支已在a1eb3b8随统一矩阵交付。len(grids)==1时用原grid、节点×通道交错payload构造一个ca.interpolant(...,"linear",...)，再以never_inline函数边界保留MX通道循环、SX调用及C生成。二维及以上仍显式组合各轴权重，避免重引IM-125混合高阶导数缺项。

新结构回归覆盖2/5节点与1/17/4096通道，检查依赖图恰有一个数据插值器。非均匀节点右胞、端胞外推、q(x)非线性高阶链式项继续保持，不clip或冻结查询。

## 方案二：固定置换与静态资源合成

矩阵表声明只提供逻辑节点矩阵与sparse=True。静态通道排列P与插值交换：P T(q)=(1-w)P t_i+wP t_(i+1)=T_P(q)。资源初始化对所有节点/样条系数一次预排，CasADi直接构造原生稀疏矩阵并执行mtimes；JAX/NumPy/Torch保留自身布局。

原资源仍按逻辑逐行通道保存。普通interpolator输出、同源不同矩阵结构和显式矩阵观测各自保持含义，不能为某个消费者改全局原序。符号值与运行参数不按默认值扫描压缩，AD仍包含M(q)dx+M'(q)x*dq及内部q(x)的高阶项。

新图结构检查按nnz和源nnz识别动态GETNONZEROS排列，包含CasADi将其融合成稀疏矩阵输出的情况，不能只用逻辑numel计数。基准旧图/仅直接查表各有1次运行排列，静态预排/实际模型为0次。

## 可运行输入与复现

公开合成基准：26个非均匀节点、680×680、每行62个唯一列、42160个系数、float64、固定种子211。每个组合三个新进程串行执行，CPU8-11、OPENBLAS_NUM_THREADS=1、Release/O3、关闭IPO；主机非独占，本会话未并发运行验证。每进程50组×100次纯C调用。

运行benchmarks/compilation/linear_preparation.py --stage table --variant legacy|model，及--stage matrix --variant legacy|direct|preordered|model；每次指定新的--output目录。--graph-only单独复查图结构，不重复已有计时。三个对照variant只存在于基准，不是生产兼容入口或用户编译配置。

三进程中位数（微秒）：纯表旧图→实际声明的C为80.49→35.83，CasADi经Python为157.01→93.22；表＋乘积的旧图/仅直接/仅预排/实际模型，C为104.61/51.88/86.99/38.42，CasADi为176.34/100.37/150.29/83.17。矩阵核C工作区253648→87045实数；原节点系数始终1096160个。CMake configure＋Release构建中位2.59–2.89s，最大单个子进程约372–377MiB。实际模型构图包含额外IR/生成准备，不与手工图构图时间比较。

纯C列来自canonical CasADi图及独立C++驱动，不含Python wrapper或只读资源包加载。另用现有matrix_resources.py对实际NativeTarget做一次独立680阶/42160系数探针，值oracle通过，30次Python-native调用中位67.36us、native构建27.58s；该探针种子214、均匀网格，单进程候选测量不与上述不同数据/入口作倍率比较。原始系列同存结果JSON。

## 直接检查与下游验收入口

最窄回归：tests/core/test_linear_resource_pipeline.py、test_linear_compact_storage.py；共享数值/AD用test_matrix_product_ad.py、test_resource_mixed_ad.py、test_resource_cubic.py及test_example_catalog.py。类型与格式走just _check-python-core，示例走just test-examples，正式文档走根just check-docs与_test-docs-runtime。

下游保持原入口：在fr_flexop独立环境运行tests/test_lpv.py、test_compilation.py、test_simulation.py --server-backend native、test_lpv.py --lpv-backend native，以及scripts/benchmark.py --backend native --model lpv --steps 3000，产物路径由该仓所有者指定。对照同一步长/step.y路径、完整96输出、原场景和调度，不把下游消除重复观测或历史ABC编译收益再计入本单。

上游实现阶段未执行这些下游命令；2026-10-16本次由fr_flexop独立仓在用户授权下补齐，报告与完整数据见末节。

## 当前下一步

本单完成。原验收第6项已由fr_flexop独立仓在用户授权下补齐，不再等待下游。后续纯观测与矩阵表乘积消费者融合属于IM-221，不能把ZOH中间矩阵物化或额外端点工作写成本单已解决；不改其所有者或状态。

## 编译期数据排列与后端lowering职责

声明层只描述矩阵数学、静态节点、查询Signal及普通乘法。资源准备保存后端无关逻辑形状/结构/系数；CasADi符号lowering准备私有CSC消费视图，其他后端保留适合自身的静态索引。

固定置换只作用于已知静态表，不依据一次运行参数或当前值判零，不新增通用优化IR、全局重写或插件平台。反序列化从同一资源语义重建；canonical符号图与native只读资源派生图各自保持相同数学及无查询后整向量排列的要求。

## 进展

- 2026-10-16：按用户确认的统一方案明确：模型声明不暴露布局，已有编译分析准备静态消费侧数据；后端lowering决定布局并调用原有计算/AD。CasADi使用CSC，JAX按实际实现保持合适布局，不强制CSC或BCOO/BCSR，不新增用户配置。积分/ZOH不纳入本单，用户自行交给其他会话实施。
2026-10-16：用户明确删除旧稀疏接口，原“模型CSR写法不变”的要求失效，后续以IM-214统一矩阵契约为准；本记录不再作为214的硬依赖。
- 2026-10-16：核对a1eb3b8后复用已有一维直接插值与静态CSC实现，不重复添加生产路径。新增13项专项回归首轮通过，补入JAX内部调度JVP/VJP/HVP后与linear/mixed/cubic/矩阵AD/catalog组合102项完成（3项CUDA条件跳过）；最终日志待核验。结构计数初版只按numel会漏掉稀疏矩阵输出中的系数排列，已改按nnz及输入nnz核对并单独重建6类图；原始计时不重跑，初始计数保留在JSON。18个新进程、全部实际C值oracle通过，正式文档和示例已同步分项范围。
- 2026-10-16：最终根四组静态门禁、API生成/漂移、Ruff/strict mypy、文档26单测/22页图示/27教学源全部通过；专项组合99通过、3 CUDA跳过，示例57通过、3显式平台目标跳过。JAX补入实际单方向jvp/vjp与HVP显式调用，最后定点通过。对照基准的legacy/direct/preordered/model均有独立数学oracle及实际生成C验证，结构按稀疏nnz复核；原始时间系列完整保留。两项核心算法复用已提交实现，本轮不再添加平行优化/旧入口；新增验收、可复现实验与文档/example闭环。完整FLEXOP条款尚未授权执行，故不把整单标done。
- 2026-10-16：FLEXOP独立仓已按用户授权完成剩余消费验收，680状态/96输出/内部调度/400步对照与3×3000步实际Plant结果已补入末节和completion_evidence；状态更新为done。

## 后续统一矩阵接口

统一接口已由IM-214及a1eb3b8交付，本单不再等待前端，也不实现或恢复旧CSR用户契约。旧工单中“先保留CSR调用不变再迁移”的计划已失效，当前接口和验收以上述目标/验收为准。

## FLEXOP独立仓验收（2026-10-16）

实际std连续LPV保持680状态、19输入、96输出、26节点和内部rho；NumPy/CasADi/native/JAX源参考30探针、6内部调度探针与DOP853、JVP及native统一步进共15项通过，另CasADi冷缓存/恢复与配置2项通过。真实计算图A/B/C/D各只有1个原节点一维插值器，通道42343/868/28453/585，查询后整条系数置换为0。IM-19保存native扩展与当前候选400×1ms同一非零fixture对照，全部状态/输出最大绝对差0，高度仍为-delta_z_E。同一当前Plant.advance、两侧都复用step.y，CPU0/单线程/Release-O3/暖机100/每批3000步/顺序交替3组：批均值中位509.0→292.7us，p95中位535.1→304.4us，耗时少42.5%。此比较包含统一矩阵及资源部署的现有升级，不把ca3666d专门验收提交称为全部收益来源。旧artifact含已删除sparse_pattern不能当前反序列化，明确核对完整ABI布局及dt后用已有native加载器读取原扩展做对照，不迁移旧IR、不加生产兼容层。完整原始序列和报告在models/fr_flexop/docs/data/im211-flexop-acceptance.json及docs/lpv-runtime-performance.md。
