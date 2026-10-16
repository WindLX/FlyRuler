---
id: IM-65
kind: work
group: std
title: 将仿真环境迁入std并补齐正式教程示例
status: done
completion_note: 环境包装器正式迁入fly_ruler_std.runtime.env，公开八对象并删除RL旧入口；可选JAX延迟加载，reset消费模型默认初态，单步/批量时序与native生命周期保留；API、渐进教程、统一示例和发行验收同步。
completion_evidence: packages/fly_ruler/python/fly_ruler_std/runtime/env/; packages/fly_ruler/tests/std/runtime/test_env.py; packages/fly_ruler/tests/std/runtime/test_public_exports.py; packages/fly_ruler/examples/std/env.py; docs/guide/components/std/08-env.md; docs/api/std/runtime/env/index.md; packages/fly_ruler/build/reports/env-migration-release/final-evidence.json
---

## 目标

将fly_ruler_rl.envs迁入fly_ruler_std.runtime.env，作为标准库正式功能入口，迁移仓内调用并删除旧入口；提供公开State、单环境和向量环境，JAX为可选依赖。同步API参考、渐进式教程和统一示例池。

## 验收

标准入口显式__all__，内部实现不额外暴露；无JAX时可导入env并运行NumPy/CasADi-native，JAX实际使用入口给出明确安装错误；reset使用声明默认初态并接受显式覆盖，三后端单环境及JAX/native批量、jit/vmap/custom_data和生命周期回归通过；RL strict及算法回归通过。可执行示例包含混合状态、三后端/向量用法，教程分段引用真实教学源；自动API、覆盖目录、链接、docstrings、docs build/漂移及隔离wheel安装验证通过。保留用户并行修改，不更改版本或发布。

## 当前下一步

迁移实现、正式API、渐进教程与示例已完成，本地候选wheel验收通过；未更新版本或发布。后续补丁发行按flyruler-release技能进行；IM-52的SAC x64缓冲dtype仍独立待办，不因env迁移关闭。

## 进展

2026-10-03：用户明确要求envs迁入std runtime/env并增加导出、API、渐进教程和example。现行八个公开对象来自RL envs入口；base/JAX模块导入时加载JAX，reset零填充未消费模型状态默认，需要与标准库可选依赖和现行初态契约对齐。EnvSpec/reward/done/rollout等算法契约继续保留RL，不扩大迁移范围。
- 2026-10-03：已关闭并归档32个完成事项，IM-65为新独立事项。环境源码、RL调用迁移、统一示例与渐进教程按互斥文件组并行实现；协调者同步两包AGENTS职责事实，并将发行验收扩展为无RL/无JAX时导入std.env及NumPy环境真实reset/step对照。正式源码未完成前不宣称迁移验收通过。
2026-10-03：唯一入口std.runtime.env导出State、两个基类、NumpyEnv、JaxEnv/JaxVectorizedEnv、CasADiEnv/CasADiVectorizedEnv；runtime根不重导出，旧RL envs/re-export删除，算法/hooks/checkpoint/rollout使用标准State。NumPy基础导入不加载JAX，JAX在实际使用时注册State PyTree；reset默认模型x/xd.build与p.default，批量B=1/4保留批次轴，显式值覆盖；step返回模型现行输出/effects，不隐式reset，State不深拷贝数组/custom_data。
2026-10-03验收：环境18项、RL27项、示例49 passed/3可选构建跳过，源码环境strict mypy5文件、root check-packages/core50/std94及examples17/RL19类型通过；完整core/std/release首轮899 passed/4 skipped，覆盖目录中继承array_type重复登记导致1失败，修正为基类规范路径后catalog与新例5项复验通过，另公开入口与catalog6项通过；实现未改动，不重复全量899。root check-docs与docs just test通过（229正式页、154正文、19个std API页面、API/docstring缺口0、示例snippet0失败、所有API漂移通过）。
2026-10-03发行验收：manylinux2.28 x86_64非editable wheel含5个新env文件/23模板，101个Python源码逐字节一致；压缩1,994,011/安装5,058,100字节。CPython3.12/3.13/3.14各pip/uv六格隔离验收全部通过：基础环境无RL/JAX/SDK依赖，NumPy reset/step默认初态，安装JAX后的单/向量环境，CasADi-native单环境及B4，记录回读、native/C++与搬迁包通过；普通用户glibc2.28容器同样实跑通过。其他平台、真机/PX4 SITL未运行，未推送/发布。
2026-10-03 文档补正：env在概览与侧栏移到排障前，保留08-env URL；std开发者概览、架构与运行时分章补齐默认初态、reset/step、State浅冻结/PyTree、批量时间、native所有权及RL分工。Prettier、154页正文检查、229页链接检查通过；证据 docs/.vitepress/config.mts、docs/dev/components/std.md、docs/dev/components/std/01-architecture.md、docs/dev/components/std/03-runtime.md。

## 历史进展
