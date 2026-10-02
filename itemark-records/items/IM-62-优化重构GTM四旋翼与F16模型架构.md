---
id: IM-62
kind: work
group: workspace
title: 优化重构GTM四旋翼与F16模型架构
status: done
completion_note: 已完成三个模型配置声明与类型契约整理、Quad统一配置校验和loader修复、GTM有类型气动资源与稀疏覆盖、F16空气数据和LEF初值职责收拢，并同步文档、回归及审查。
completion_evidence: models/fr_quad/src/fr_quad/config.py；models/fr_gtm/src/fr_gtm/resources.py；models/fr_f16/src/fr_f16/model.py；三个模型tests与just check/test输出；just check-packages/check-models/check-toolkit/check-docs；GTM/F16 just build；Standards/Spec双轴审查及复核记录。
---

## 目标

按现行 Signal-first DSL、显式配置关联和深 module 的最佳实践，优化调整 fr_gtm、fr_quad、fr_f16。先确认数值契约和架构候选，再按用户选定方向分阶段实施，保持 SI/NED/FRD、scalar-first BODY→NED 四元数、完整变量路径以及已有参考轨迹契约。

## 验收

- 三模型显式关联配置类型，核心源码不使用 Any/getattr/hasattr；系统装配、模型专有物理与有类型气动资源职责清晰。
- 配置/声明/物理回归与模型完整 test 通过；涉及的现有冻结参考和 NumPy/CasADi/native/JAX 回归通过。
- 正式模型章节与生成 API 同步，四组根级 check 和构建通过；两轴审查无未解决问题。
- 保留用户既有修改；不创建分支、不推送，按用户本轮调用的 implement 技能仅在当前分支提交本轮改动。

## 当前下一步

实现与验证完成。保持既定完整变量路径和数值契约；后续模型变更另立工作事项。

## 进展

- 已读取根及三个模型 AGENTS.md，并分别运行 just --list。
- Itemark 查重未发现覆盖三模型实现架构优化的现有工作；IM-19 管理文档审阅，IM-40 是已完成的 GTM 四元数矩阵修复，本事项保持独立。
- 初步发现三个根 System 使用裸装饰器接收配置，GTM/F16 系统有 Any 类型逃逸；正在核对现行 DSL 与测试。
2026-10-02：只读架构扫描完成，未发现 CONTEXT.md 或 docs/adr；临时 HTML 报告已生成并通过 xdg-open 打开，候选为 Quad 配置、GTM 资源/派生配置、F16 空气数据/LEF。
具体发现：Quad TOML loader 遗漏 drag_speed_epsilon 且标定轴/时间常数/区间校验不足；GTM 资源 Any 字典与 getattr 配置合并耦合；F16 大气选择、host 公式及结果类型重复；三模型配置声明尚未显式注册 config。
基线验证：三个模型分别 just check 全通过；GTM just test-one tests/test_config.py 11 passed，Quad 同项 6 passed，F16 just test-one tests/test_system.py 14 passed。完整模型测试、冻结轨迹、多 backend 与根级检查尚未运行。模型源码、示例及用户已有修改未被本轮改动。
用户授权直接实施三个候选并安排 GPT-6 Luna 并行；保留用户既有示例/正文修改，在现有分支开发。
2026-10-03：GTM 与 Quad 由 GPT-6 Luna 并行实施，F16 由主代理实施。Quad 配置和默认调用回归已整合，最终模型全套 53 passed；F16 全套 27 passed，含 NumPy/CasADi/native/JAX，example-inspect/example-simulate 通过。根 check-packages/check-toolkit 通过。
使用 TDD 在公开配置构造/加载和声明配置接口验证修复；LEF 初值与运行时平衡覆盖两大气温度转折/截断。已安排 code-review 的 Standards/Spec 双轴审查；Spec 提出 GTM aero稀疏覆盖/aircraft派生的直接回归缺口，正在补齐。
2026-10-03：最终双轴审查收尾：Spec提出的GTM气动稀疏覆盖/aircraft派生/轴递增回归已补齐；Standards提出的新资源模块摘要中文规范问题已修复并重新生成API。两轴复核均无未解决问题。四组根静态门禁已通过，GTM完整66项数值回归正在运行。
2026-10-03：最终验证：GTM just test 66 passed（473.08秒），后续配置窄测14 passed；Quad最终全套53 passed，F16全套27 passed，三模型共146 passed。四组根级check全部通过，API重新生成及漂移校验通过；GTM/F16 build成功且wheel包含新模块与气动资源。Standards/Spec复核均0项未解决。
2026-10-03：GTM example-simulate 通过；example-inspect 首次因当前 core Python 与旧 Rust 扩展的 state_defaults 接口错位失败。使用 uv sync --reinstall-package fly-ruler --locked 刷新扩展，再用 uv sync --locked --group dev --all-packages --extra jax 恢复完整开发依赖；uv run --no-sync python examples/inspect_model.py 重跑通过。未修改或提交其它任务的 core 源码。

## 历史进展

无。
