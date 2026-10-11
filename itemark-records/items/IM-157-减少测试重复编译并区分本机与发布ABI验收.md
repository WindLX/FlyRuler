---
id: IM-157
kind: work
group: workspace
title: 减少测试重复编译并区分本机与发布ABI验收
status: done
completion_note: 已减少GTM/F16相同模型与对照轨迹重复编译，修正native复用的lru_cache默认参数键，消除根pre-commit重复文档静态检查；本机/发布wheel验收显式区分，发布GLIBC2.28基线保持。GTM117项各文件及F16全套27项通过，修正后backend文件复跑成功，文档和Itemark已同步。用户授权本轮本地提交及v0.1.2标签；全部ROS2改动保留，不推送。
completion_evidence: models/fr_gtm/tests/test_system.py；models/fr_gtm/tests/test_backends.py；models/fr_gtm/tests/test_cubic.py；models/fr_gtm/tests/test_torch_backend.py；models/fr_f16/tests/test_system.py；models/fr_f16/tests/test_backends.py；justfile；packages/fly_ruler/tests/release/test_gate_recipes.py；packages/fly_ruler/tests/release/test_native_abi.py；packages/fly_ruler/tests/release/verify_wheel.py；RELEASING.md；CONTRIBUTING.md；docs/dev/index.md；本机报告packages/fly_ruler/build/reports/test-opt-local/evidence.json。具体命令、耗时和未运行项见进展。
---

## 目标

在保留现有数值断言和后端/构型覆盖的前提下减少重复构图编译、共享对照模型与重复文档检查；区分本机wheel功能验收和正式manylinux2.28发布验收。

## 验收

对比相同测试集耗时并执行模型分组回归；验证fixture不共享可变运行状态、发布profile继续拒绝GLIBC>2.28、本机profile记录实际依赖并检查加载；文档与Itemark同步，ROS2相关既有改动保留。

## 当前下一步

本轮测试优化和验证已完成，按用户授权纳入v0.1.2本地标签。远程发布另按授权推进；正式Linux产物继续使用manylinux2.28构建与release profile验收。

## 进展

- 2026-10-11：优化前GTM system两项相同默认模型测试合计27.07秒（17.20+9.87），完整上轮GTM862.50秒、F16204.91秒。正式GLIBC基线来自.github/workflows/build-wheels.yml的manylinux2.28；目前本机验收不区分profile。
- 2026-10-11：GTM默认模型两项复测原编译两次22.15秒（11.11+11.04），fixture后一次10.52秒，后续调用<0.005秒。F16完整27项81.99秒对照上轮204.91秒，数值断言和参数组合不变。根门禁dry-run回归确认pre-commit及单独test-docs均只有一次文档静态检查和API漂移；CI9项、发行18项、四组根静态检查通过。
- 2026-10-11：真实本机wheel用local profile的CPython3.12/uv完整隔离安装验收退出0：NumPy/CasADi/JAX、native/batch、搬迁及新进程重载、C++生成工程、矩阵布局等通过，报告GLIBC2.34。对同一个实际已安装扩展调用默认release profile，仍正确拒绝GLIBC2.34>2.28；没有修改发布基线。
- 2026-10-11：门禁recipe dry-run回归放在包级tests/release，避免给现有仅Python标准库的远程CI范围回归引入just依赖；发行19项、CI8项通过。GTM backends23项147.05秒（上轮275.17秒），cubic5项88.25秒（上轮121.41秒），其他回归继续执行。相邻全套对照的缓存状态与并行负载未固定，不作为严格冷编译或单因子性能结论。
- 2026-10-11：实际readelf确认本机_core.abi3.so引用pthread_key_create、pthread_key_delete、pthread_setspecific的GLIBC_2.34版本。RELEASING解释Python abi3与manylinux平台兼容性的区别；CONTRIBUTING及docs/dev/index同步fixture与文档门禁复用方式。
- 2026-10-11：复核发现lru_cache将省略enable_ground和显式False分为两个键，修正GTM/F16 native转换调用为与已有CasADi候选一致的省略/True形式，确保两种构型都真正复用。变更后再跑受影响backend文件；GTM参考11项118.26秒通过。
- 2026-10-11：首次GTM全套在system缩比地面参数用例失败：本轮fixture复用误把默认fullscale=True模型用于is_fullscale=False。原数值断言抓住重量/支撑力不一致；已改为fullscale复用默认模型，缩比独立构图，复跑system整文件。其余已完成文件保持通过；torch文件尚未由首次全套执行。
- 2026-10-11：实际验证命令：根just check-packages/check-models/check-toolkit/check-docs均退出0；just check-ci test-ci退出0；uv run --no-sync pytest packages/fly_ruler/tests/release -q为19项通过；just _test-docs-runtime包含文档单测19项、图示检查与教学脚本20个均通过。本轮没有重跑未变动的完整Rust/core/std/quad/eVTOL/RL/toolkit测试，也没有运行SDK、Godot或正式manylinux容器发布验收；这部分沿用上轮结果而不记作本轮执行。
- 2026-10-11：纠正构型复用后，just test-one tests/test_system.py在GTM目录13项全部通过，62.38秒（上轮133.50秒）。当前仅剩canonical cache key修正后的GTM/F16 backend文件与GTM Torch文件复跑。CUDA本机可用，保留原精度/设备覆盖。复跑验证在拥有84GiB可用内存的开发机上并行执行，标准GTM recipe仍逐文件串行隔离。
- 2026-10-11：最终canonical key修正后，GTM just test-one tests/test_backends.py为23项138.51秒、test_system.py为13项62.38秒、test_torch_backend.py为4项67.94秒；F16 test_backends.py复跑9项58.70秒，先前完整just test为27项81.99秒。GTM其余文件首次逐文件已全部通过，合计覆盖117个原有用例；首次just test的构型fixture失败已修正并整文件复验，不将该首次退出1的命令写成成功。
- 2026-10-11：最终按文件成功结果相加的GTM pytest时间512.09秒（上轮862.50秒）；这是分次执行文件的累计用时，非一次完整命令的墙钟耗时，也非控制了冷缓存和负载的单因子性能测量。所有原数值断言/参数/后端保持；ROS2/RT文件哈希、原index和子模块状态核对不变，justfile保留原ROS2 SDK两处接入。
- 2026-10-11：用户明确授权提交本轮改动并创建fly-ruler 0.1.2标签。根just check-versions及version.py check --expect v0.1.2通过，14来源均为0.1.2；本地与origin未发现该标签。提交继续排除全部ROS2/RT内容，包括justfile中的两处混合SDK接入，保留原index和子模块dirty状态。仅本地操作，不推送、不触发发布。

## 历史进展
