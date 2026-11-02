---
id: IM-240
kind: work
group: workspace
title: 准备fly-ruler 0.1.6版本与发行说明
status: done
completion_note: fly-ruler 0.1.6本地发布准备完成：统一六处版本来源并刷新锁，整理v0.1.5之后发行内容和迁移要求，修正发布文档/技能的旧工具发行描述。完整根just pre-commit与check-versions通过；当前wheel/sdist已构建并在CPython3.12+uv干净环境完成local profile验收。仅准备，未提交、推送、打标签或上传。
completion_evidence: RELEASING.md；.agents/skills/flyruler-release/SKILL.md；results/release-0.1.6/{locks,versions,editable-build,pre-commit,build,sdist,wheel}.log；results/release-0.1.6/wheel/evidence.json；dist/fly_ruler-0.1.6-cp39-abi3-linux_x86_64.whl；dist/fly_ruler-0.1.6.tar.gz
---

## 目标

准备fly-ruler 0.1.6：经统一版本入口同步core/std、Rust与Graph/Plot，整理v0.1.5之后发行说明、破坏性迁移与当前发行链。仅本地准备；proto/stick保持独立版本，不提交、推送、打标签或上传。

## 验收

六处fly-ruler版本来源均为0.1.6，锁文件同步；发行说明与当前源码/工作流一致，保留既有历史；运行版本校验和适用发布门禁，构建并验收本机wheel/sdist，准确记录跨平台及远程验证边界。

## 当前下一步

本地准备已交付并被IM-241实际发布流程消费；0.1.6现已在PyPI/GitHub正式发布，发行范围与验收边界见IM-241。

## 进展

- 2026-11-02：已通过just set-version将fly-ruler六处共同来源从0.1.5同步为0.1.6；离线刷新uv/pnpm锁并用cargo metadata --locked核对，根check-versions通过（fly-ruler0.1.6、proto0.4.0、stick0.1.2各自一致）。整理v0.1.5之后Graph/Plot迁移、Record接口、cubic切线外推、native实例并发、CMake输出及退役删除项；修正RELEASING与项目发布技能的独立工具包旧描述，历史0.1.5及更早发行内容保留。正在刷新本地editable并运行完整just pre-commit。
- 2026-11-02：0.1.6本机wheel/sdist已构建，sdist库存校验通过；最终wheel在全新CPython3.12+uv环境按local profile完成完整验收：NumPy/CasADi/JAX十步轨迹、Recorder/Loader、Graph/Plot网页/二进制、native与batch归档及搬迁恢复、生成C++工程均通过。报告results/release-0.1.6/wheel/evidence.json；本机扩展GLIBC要求2.34，不作为manylinux2.28正式发行产物。完整pre-commit已通过全部静态检查和Rust231项，正在Python全量数值/工程回归。
- 2026-11-02：完整pre-commit的core/std/release全量回归完成：1816 passed、51 skipped、2 subtests passed；教学示例64 passed、3 skipped。51项为既有环境条件（CUDA不可用/安装后端时缺失代理不适用），示例3项为显式native/C++/PX4环境目标未启用。正在继续四模型、Graph/Plot真实浏览器与文档完整门禁，尚未把准备事项标为完成。
- 2026-11-02：后续用户授权提交、推送和无Actions额度下的手动正式发布，改由IM-241执行；0.1.6已发布到PyPI/GitHub，标签2c15bab，发布范围Linux/Windows x86_64及sdist，Windows宿主验收按用户后续指示省略。原本地准备验证仍有效。

## 验证结果

完整根just pre-commit以0退出：四组静态检查、Rust231项、Python core/std/release1816项（51项按环境跳过，2个subtests通过）、教学示例64项（3项显式环境目标跳过）、四模型、Graph/Plot单测及真实浏览器、文档工具/图示/29个引用脚本和CI11项均通过。check-versions确认fly-ruler0.1.6、proto0.4.0、stick0.1.2各自一致。当前wheel/sdist库存及local profile完整隔离安装验收通过，GLIBC要求2.34；无Windows/macOS/arm64或manylinux2.28正式候选验收，不将本机文件作为五平台正式发布证据。
