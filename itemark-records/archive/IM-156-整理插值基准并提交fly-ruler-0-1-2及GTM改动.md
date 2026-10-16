---
id: IM-156
kind: work
group: core
title: 整理插值基准并提交fly-ruler 0.1.2及GTM改动
status: done
completion_note: fly-ruler 0.1.2及fr_gtm相关改动、docs、38组benchmark证据已完成本地提交；完整根门禁与本机隔离功能验收通过，全部ROS2/RT改动及暂存状态保留。正式manylinux2.28 ABI验收未通过本机GLIBC2.34限制，未发布。
completion_evidence: 提交c38972010c55ed26af2b3cd01a26ef086517c0eb；docs/dev/components/core/13-interpolation-benchmarks.md；packages/fly_ruler/benchmarks/interpolation/2026-10-11.json；RELEASING.md；根just pre-commit退出0，check-versions及发行回归14项通过；本机wheel/sdist归档与CPython3.12隔离功能验收通过，ABI验收GLIBC2.34不满足2.28。
---

## 目标

按用户授权提交 fly-ruler 与 fr_gtm 相关源码、docs 与 Itemark，并用版本recipe将fly-ruler及Graph/Plot统一到0.1.2；保留全部ROS2/RT相关改动及原暂存状态，不推送、不打标签或发布。

## 验收

补独立插值benchmark页面、导航与可追溯测量数据；纠正记录中的现行源码/文档入口；版本与锁文件一致，相关门禁和发行结构回归通过。分范围本地提交后，仅剩用户要求保留的ROS2/RT接入改动。

## 当前下一步

本轮本地交付完成；仅保留用户指定的ROS2/RT改动。后续门禁提速、性能优化或正式发布另按用户授权推进。

## 进展

- 2026-10-11：用户明确全部ROS2相关改动不提交；fly-ruler与fr_gtm在同一主仓。本轮14处版本由just set-version 0.1.2同步，cargo metadata/uv lock/Graph与Plot pnpm锁刷新完成。独立benchmark正文及导航、36组无本机路径测量JSON落盘，现行Itemark证据入口更新。新增cubic令模板数从23到24，已同步wheel/sdist验收、必需资源文件及排除benchmark开发数据；发行结构窄回归通过。0.1.2 editable已构建；正在跑根just pre-commit与本机wheel/sdist检查。
- 2026-10-11：本机wheel实际验收发现Maturin的wheel相对路径不匹配原python/**缓存排除规则，导致pyc进入包；已改用通配**/AGENTS.md、**/__pycache__/**、**/*.pyc，并补静态打包契约。重构建wheel/sdist，不删除用户缓存或编译产物；执行实际归档检查与CPython3.12/uv隔离安装验收。
- 2026-10-11：本机wheel/sdist实际内容检查通过：24模板、7,646,714字节安装体积、sdist199文件；新cubic模板与共享/JAX资源模块存在，开发benchmark/pyc排除。本机wheel为manylinux_2_34，仅做本机验收，不声称正式manylinux2.28或公开发布。测量记录扩为38组，补齐首版GPU FP64原始精度对照；正在运行根pre-commit及CPython3.12/uv隔离验收。
- 2026-10-11：隔离验收器通过base安装/来源隔离和NumPy basic任务后，在正式ABI检查处按预期拒绝本机GLIBC2.34（发布要求<=2.28）。不放宽发布门槛；继续在该隔离环境单独跑NumPy/CasADi/JAX及native功能与cubic示例，以明确区分本机功能成功和manylinux发布兼容性。
- 2026-10-11：本机wheel隔离CPython3.12/uv功能验收通过：site-packages独立导入、无源码/SDK/RL依赖、NumPy/CasADi/JAX十步、Recorder/Loader、native/batch及搬迁重载、独立C++工程编译执行、矩阵布局，24模板；安装包cubic示例的值/梯度/Hessian通过。正式manylinux2.28门槛未通过（本机GLIBC2.34），未发布或推送。根pre-commit包级Python1171+4skip已通过。
- 2026-10-11：安装包JAX cubic专项jit/vmap/JVP/VJP/嵌套Hessian通过。提交范围61文件在独立Git index审阅，主仓ROS2导航只保留在工作树，不进入提交；原ROS2 .gitmodules/gitlink暂存内容、28个保留文件哈希及子模块dirty状态已对比未改变。等待完整pre-commit结束后执行本地提交。
- 2026-10-11：0.1.2已同步14来源并通过check-versions；新包专项发行回归14项通过。根pre-commit静态阶段（含CI范围）成功，Rust218、Python1171+4skip、examples50+3skip、RL28成功，四模型回归正在进行。benchmark记录38组，提交清单61文件；源树与ROS2保留边界已核对。
- 2026-10-11：根just pre-commit完整退出0：四组check/test与CI检查、CI8项通过；Rust218、core/std/release1171+4skip、examples50+3skip、RL28、四模型203、工具/文档回归全部成功。安装后cubic CasADi值/梯度/Hessian及JAX jit/vmap/JVP/VJP/嵌套Hessian成功。对发行测试函数位置做了小幅整理后另复跑14项发行回归及Ruff通过。
- 2026-10-11：61文件已提交为c38972010c55ed26af2b3cd01a26ef086517c0eb，标题feat(core): 统一C²插值、接入GTM并升级至0.1.2。ROS2/RT文件、主仓接入及子模块原暂存与dirty状态保留；未推送或打标签。完成记录单独归档到本地提交。

## 门禁耗时

本次GTM各测试文件合计862.50秒（14分23秒），backends275.17秒、cubic121.41秒、reference175.43秒、system133.50秒、torch_backend112.74秒；F16全套204.91秒；core/std/release1171项312.18秒。GTM justfile为避免同进程编译对象累积约13GB导致16GB runner OOM，按文件隔离进程，进程间lru_cache无法复用；后端/构型/积分器组合与native/JAX冷编译是重要成本。根门禁还重复执行部分示例与文档check。本轮版本/文档阶段复跑上一轮完整数值门禁增加了重复成本；尚未改变门禁策略或测试隔离。
