---
id: IM-205
kind: work
group: core
title: 紧凑多输出插值与通用稀疏matvec融合
status: done
completion_note: 紧凑原节点插值及通用静态CSR/动态系数乘积的声明、各后端、AD、加载和文档示例已交付。
completion_evidence: packages/fly_ruler/tests/core/test_sparse_matvec.py; packages/fly_ruler/tests/core/test_linear_compact_storage.py; packages/fly_ruler/examples/core/sparse.py; packages/fly_ruler/benchmarks/compilation/2026-10-16-hybrid.json
---

## 目标

B：实现通用的紧凑多输出线性插值，以及可与其融合的静态稀疏模式+动态系数matvec。由用户接手实现；不引入只识别FLEXOP、空速或680阶的数学原语。

## 验收

- 一维26节点×N输出资源保存原26×N表，不预复制成25区间×2端点=50×N；N维表按当前胞读取角点，不预复制所有胞的2^D端点。保留节点右胞、端胞外推、输出顺序及已有高阶混合AD。
- 数万输出的插值加权和乘积保留张量/函数或循环表示，不生成数万项独立内联标量表达式。
- 通用稀疏乘积对动态values和x都可求导，JVP/VJP/HVP含查询依赖；CSR到CasADi CSC的重排在构建时完成。显式结构零与运行参数恰为零严格区分，不阈值截断小系数。
- 检查非均匀/多维网格、节点两侧与外推，复用已有linear混合AD和cubic回归；不以纯1D测试代替多维交叉导数验收。NumPy/JAX/CasADi/native相关值与导数遵守同一契约。
- 使用合成数据提供可公开规模复现；用FLEXOP的26点、内部调度探针/DOP853作下游验收。报告表存储、最大函数规模、构建RSS/时间与运行速度，不仅比较外层图节点数。

## 当前下一步

B已完成。继续IM-206公共C发射与分单元构建。

## 实现入口与接口方向

- packages/fly_ruler/python/fly_ruler_core/codegen/casadi/resources.py::build_linear_interpolant：当前预打包所有胞角点，并逐输出形成SX加权。
- packages/fly_ruler/python/fly_ruler_core/api/resource_namespace.py及codegen/resources.py：现有资源声明、payload及数学契约。
- packages/fly_ruler/python/fly_ruler_core/api/math_namespace.py、Rust op spec/IR、各后端lowering：目前没有显式通用CSR matvec，需同时完成声明/形状/持久化/能力边界。
- 现有资源测试及[[IM-125]]、[[IM-159]]：保留多线性跨轴混合导数，不退回会丢失高阶项的实现。

接口草案（名称由实现确认，非已存在API）：

```python
values = table(query)  # 动态nnz系数
result = fr.math.sparse_matvec(values, x, pattern=pattern)
```

pattern为静态shape/row_ptr/columns元数据，可序列化且不进入动态状态；大索引数组通过现有payload机制，不塞入普通标量属性。表和matvec可以分别使用；仅对适用的相邻纯函数执行融合。

## 数学与AD契约

每行按静态非零模式求和；一维插值融合后：

```text
y[r] = sum(((1-a)*M[i,e] + a*M[i+1,e]) * x[col[e]])
```

对普通稀疏乘积，每个非零项e（行r、列c）：

```text
dy[r] += dvalues[e]*x[c] + values[e]*dx[c]
bar_values[e] = bar_y[r]*x[c]
bar_x[c] += values[e]*bar_y[r]
```

对y=M(V)x：dy=M(V)dx+M'(V)x*dV。若V由状态计算，不得冻结V；完整f=A(V)x+B(V)u的Jacobian含`[A'(V)x+B'(V)u] * grad(V)^T`。高阶导数继续通过这些可微表达式计算；节点/clip按现有分段规则，不假设边界光滑。

同网格、同查询可共享区间/权重。RK阶段的状态和V不同，不跨阶段缓存旧查询。模型级clip与通用表外推分层保留。

## 已有证据

- models/fr_flexop/docs/upstream-codegen-design.md第4节及docs/native-codegen.md。
- models/fr_flexop/docs/data/native-codegen-diagnosis.json：A/B/C/D公共非零项合计72251；原26节点1878526个数被角点打包成3612550个数，生成C中约88.80MB是常量表文本。
- 相同原A(V)x的隔离实验：除常量表外的C从8.09MB降到0.79MB；MX稀疏内核GCC O3实际编译4.23s、最大RSS约523MiB，5个速度的完整680输出和原表乘积差为0；查询速度导数与区间斜率一致。该小内核结果不是整机优化已完成。
- 原数据仍保留全部小非零系数。2651项在26点完全相同，可精确分离；近似相同不能据此合并。

## 范围边界

不降阶、不更换LPV内部调度、不冻结可变参数、不静默换后端。native编译单元C后置；本项先解决资源与数学运算的结构表示。FLEXOP的高度通道变更不改变本项通用数学契约。

## 进展

2026-10-16：用户要求将A/B写入本地IM并自行实现；此处为实施交接，不创建远程GitHub工单。
2026-10-16：由同一实际修改者协调CasADi资源边界；沿用现有payload/IR与各后端，不新增专用FLEXOP原语。
线性资源已改原节点存储+MX局部向量读取；生成源码一次加载表，不按输出通道重复生成payload表达式。新增fr.resource.sparse_pattern与fr.math.sparse_matvec，Rust op/形状/资源kind、NumPy/JAX/Torch/CasADi/native、缓存身份及assets恢复贯通。CSR规范索引构建时转换CSC结构/置换；动态values与x均可求导，不截断小系数。当前复用CasADi符号组合，不维护第二套手写融合native/AD规则。
26×4096表三进程冷compile21.67→3.88s，读取表数字204800→106496（等于原表26×4096），最大函数25278→103行；32640项动态稀疏调度冷compile4.28s、最大函数110行。32768输出新实现单次5.01s，旧基线C编译693s时主动停止，记录为未完成下界，不宣称完整倍率。新增2D非均匀查询、节点/外推、JVP/VJP/HVP、生成C、新进程大索引payload与保存加载回归；公开示例core/sparse.py及user/dev/api文档已更新。
- 2026-10-15：2026-10-16：补齐空CSR模式NumPy原始输出float64契约，避免空bincount返回int64；27项稀疏回归通过。
- 2026-10-15：最终联跑core/std/release/examples共1447项通过、54条件跳过、2子测试通过；补齐数学算子索引表后文档工具24项、API漂移、图示及真实教学源通过。保留NumPy/CasADi/JAX/Torch值/AD、CSR空模式及新进程加载验收。

## 相关事项

A由[[IM-204]]独立追踪；本项可先做紧凑资源基线，不设置不必要的硬串行依赖。
