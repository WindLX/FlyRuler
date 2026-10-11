---
id: IM-154
kind: work
group: core
title: 聚合插值资源并优化cubic求值及嵌套AD
status: done
completion_note: A/B/C已完成；统一资源准备、MX map/forward AD、JAX局部切片与解析JVP交付，数学及全工作区门禁通过。
completion_evidence: packages/fly_ruler/python/fly_ruler_core/codegen/resources.py; packages/fly_ruler/python/fly_ruler_core/codegen/casadi/resources.py; packages/fly_ruler/python/fly_ruler_core/codegen/jax/resources.py; packages/fly_ruler/tests/core/test_resource_cubic.py; packages/fly_ruler/tests/core/test_resource_cubic_artifacts.py; docs/dev/components/core/09-backend-lowering.md; docs/dev/components/core/13-interpolation-benchmarks.md; packages/fly_ruler/benchmarks/interpolation/2026-10-11.json
---

## 目标

按A资源准备与payload归并、B CasADi/native离散读取和导数融合、C JAX求导与收缩优化依次实施，保持C²数学和公开声明interface。

## 验收

删除独立cubic语义拒绝与marker，保留输入数值校验；公开1～4D值/梯度/Hessian、嵌套AD、SX/MX/JAX/Torch/native/C、缓存搬迁与实现指纹通过。记录同规格大表、Aero和GTM性能及CPU/GPU精度，不设任意速度门槛，不改默认linear/原表/控制器。

## 当前下一步

本轮A/B/C已交付；默认linear保留。下游可在真实闭环选择cubic后复核case6/Backup/QP/150秒任务，再按实际负载决定融合底层内核。

## 进展

2026-10-11用户授权按A/B/C顺序推进。此前IM-151/152为首版交付历史；本项变更取消旧cubic明确拒绝保证，允许消费路径自然错误或旧保存函数继续执行。保留已有脏改动，不创建分支/提交/推送。
- 2026-10-11：A完成：共享codegen/resources.py收拢节点/值/输出校验、紧凑样条准备与payload装配，声明仅注册元数据。validator、marker、三处拒绝和对应旧拒绝测试删除；新增共享准备模块指纹回归。core严格类型55文件和示例18文件通过，cubic/既有linear资源窄回归107项通过。开始B能力原型。
- 2026-10-11：B公开资源107项通过；MX函数边界+forward AD消除离散系数读取零方向的导数调用。正式4D大表native值+gain30.28us，C JIT gain+JVP48.69us，纯值7.37us；JVP编译8.05s，子进程峰值409MiB。原首版49.81/94.74/7.59us，15.70s/867MiB。正在验证高阶组合及真实Aero/GTM。
- 2026-10-11：B真实Aero：native值+舵效gain179.75us，gain+外层JVP256.95us，纯值20.87us；冷编译27.31s/JVP另编译14.05s，子进程峰值2.34GiB，产物14.24MiB。首版450.23/677.48/22.07us，122.80/574.38s，17.73GiB。SX/MX三/四阶混合导数+反向AD+serialize新增2项通过；不要求C³拼接。
- 2026-10-11：C已接入codegen/jax/resources.py adapter，模板仅传payload；程序指纹覆盖JAX构图。dynamic_slice+解析custom_jvp复用收缩前缀，HIGHEST保留。57核心文件/18示例严格类型通过；原型五层JVP/VJP/混合AD通过，新增公开非多项式节点/域外、四阶混合AD、斜率RHS的JAX积分JVP与缓存指纹7项通过。正式CPU B256 gain+JVP：3D linear86.93/cubic162.78us、4D143.23/456.60us；首版cubic606.00/875.32us。
- 2026-10-11：正式B最终map表示：4D纯值/值+gain/gain+JVP7.38/28.35/46.54us；native冷8.31s/JVP12.09s/子峰0.40GiB。Aero166.80/236.95us、冷30.18s/JVP19.29s/子峰2.31GiB；GTM native113.34us和100步11.33ms，CasADi565.45us/56.15ms。GPU公开B256 FP32 3D linear112.82/cubic113.93us、4D143.84/149.40us。当前4D FP32多轴外推Hessian对FP64最大差0.159（首版0.113），域内3.66e-4；FP64 CPU/GPU Hessian最大差1.54e-10。数学合同以FP64验收；没有引入C/C++外部内核或FFI。矩阵化MX收缩让native高阶热调用回退，已排除。
- 2026-10-11：最终插值窄回归114项通过；根check-packages/check-models/check-toolkit/check-docs通过（文档API已按recipe再生）。test-packages：Rust218、core/std/release1163+4skip、examples50+3skip、RL28通过；test-toolkit通过。当前GTM cubic100步终态与首版及native/CasADi完全相同；大表gain/JVP与首版相同。GPU静默独占复测3D linear111.55/cubic113.10us、4D140.54/144.42us，文档更新。test-models/test-docs仍在运行。
- 2026-10-11：test-models与test-docs完整通过：四模型203项；文档工具19项、正式页构建/格式/类型/链接/正文/API漂移、图示和20个真实示例均通过。四组check-*及test-*门禁全部成功。窄114项、包级Rust218+Python1163(4skip)+examples50(3skip)+RL28、工具Deno39/49+frontend39+Python22。初次文档格式和API漂移已按统一prettier与just api修复；4D远外推新增探针曾有约1.16e-9消去误差，独立样条回归使用距各轴边界0.2的外推点保持FP64紧容差，GPU远外推误差另实测报告。

## 历史进展

## 验证命令

UV_NO_SYNC=1 just check-packages/check-models/check-toolkit/check-docs；UV_NO_SYNC=1 just test-packages/test-models/test-toolkit/test-docs（四命令分别运行）。窄测试为 .venv/bin/python -m pytest -q packages/fly_ruler/tests/core/test_resource_cubic.py packages/fly_ruler/tests/core/test_resource_cubic_artifacts.py packages/fly_ruler/tests/core/test_codegen_resources.py packages/fly_ruler/tests/core/test_resource_mixed_ad.py（114项）。doc API 用 cd docs && just api 再生。性能复现见 packages/fly_ruler/scripts/benchmark_cubic.py 与 docs/dev/components/gtm/02-aero-data.md；数据在 build/cubic-opt/。未运行 SDK/Godot/HITL/跨平台 native 构建、可选C++/PX4教学工程、case6/Backup/QP/150秒闭环。
