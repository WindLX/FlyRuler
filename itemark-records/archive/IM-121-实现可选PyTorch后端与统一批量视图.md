---
id: IM-121
kind: work
group: core
title: 实现可选PyTorch后端与统一批量视图
status: done
completion_note: 可选TorchTarget、可微标量和统一批量视图、Torch环境、缓存持久化与标准记录已交付。专项114项含CPU/CUDA两种精度通过，真实GTM及全量包和模型回归通过；文档API生成和根级四项检查通过。性能结果与未运行显式环境目标已记录。
completion_evidence: packages/fly_ruler/tests/core/test_torch_codegen.py; packages/fly_ruler/tests/core/test_torch_batch.py; packages/fly_ruler/tests/core/test_torch_artifacts.py; packages/fly_ruler/tests/std/runtime/test_torch_env_record.py; models/fr_gtm/tests/test_torch_backend.py; packages/fly_ruler/scripts/benchmark_backends.py; docs/guide/components/core/04-run.md; docs/api/core/runtime/index.md
depends_on:
- IM-120
---

## 目标

直接从现有IR生成可微PyTorch模型，并复用统一固定批大小视图、标准环境和记录接口。

## 验收

CPU/CUDA和float32/64；RK4/RKMK、零流、Jacobian外层求导、批量、保存加载和记录回读通过。

## 当前下一步

已完成；等待用户审阅代码。

## 进展

- 2026-10-04：已实现模型级TorchTarget设备精度与缓存身份、标量生成、通用BatchModel、Torch环境和记录边界。PyTorch标量82例及GTM CPU/CUDA×float32/64四例通过；正在补重复索引update_at语义、逐行起点时间与公开面门禁。
- 2026-10-04：PyTorch专项最终114项通过：CPU/CUDA×float32/64，批量逐行起点与时长、零时长跳过、命名梯度、Jacobian外层梯度、缓存和记录。根test-models四模型全通过；check-torch core53/std97类型检查通过。首次全量包8个旧默认/形状断言失败正在迁移后复跑。
- 2026-10-04：性能实测：scripts/benchmark_backends.py --iterations 1000 --native-threads 1；Linux7.2.8、i9-14900K、Python3.12.11、Torch2.14.1+cu130、RTX5090。双状态RK4摆、10次预热、no_grad、CUDA同步。NumPy/CasADi/native标量热调用17.98/6.63/6.52µs；冷编译92.1/20.9/3609.4ms，缓存7.1/7.3/14.3ms。TorchCPU/CUDA float64标量热调用107.53/369.14µs，冷编译10.1/9.6ms，缓存6.5/6.7ms；B1/16/64/256 CPU热调用301.64/307.13/304.47/319.54µs，CUDA765.68/669.68/692.99/658.58µs；视图创建0.1–0.3ms。native B1/16/64/256热调用18.03/10.08/11.08/15.25µs，批产物构建约3.5–3.8s。完整结果保存在本地忽略产物build/backend-benchmark.json，脚本可复现。仅该小模型实测CasADi约2.7倍；Torch为可微与规模化而非小模型速度，普通Linux计时不是WCET。
- 2026-10-04：根级check-packages/check-models/check-toolkit/check-docs最终通过；test-models四模型186项通过；test-toolkit Python22项及Deno回归通过；test-docs19单元测试与19示例脚本通过；RL28项通过。全量core/std/release1095项通过、4依赖已安装情形跳过；教学示例最初5项失败，正在修正CasADi输出JSON布局及cubic解析期望后单独复跑。SDK隔离环境、Godot/HITL、PX4/C++显式示例构建不属于本次改动，未运行。
- 2026-10-04：更正上条模型测试数量：四模型合计171项（Quad53、GTM85、F16 27、eVTOL6），不是186项；全部通过。
- 2026-10-04：收尾教学源回归50 passed、3 skipped（显式native/C++/PX4构建目标）；math/resources专项10项通过，最新示例与benchmark的18文件类型检查、Ruff及git diff --check通过。root test-packages原运行在examples阶段5失败后停止；修复只涉及该教学源，按受影响范围复跑test-examples全通过，并独立完成RL28项，无需重复已通过core/std/release1095项。
- 2026-10-04：补充记录验收初跑时，测试误将共享一维u按二维索引导致2失败；按Recorder已有(B,steps,D)合同显式展开共享输入后，Torch标量/B1/B3三项均通过，完整核对x/xd/u/p/y及时间往返；无运行时实现改动。

## 历史进展
