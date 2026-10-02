---
id: IM-24
kind: work
group: docs
title: 重写 core 与 std 的示例池
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-9
---

## 目标

按文档标准重写 `packages/fly_ruler/examples/` 下的 core 与 std 示例，使每个示例聚焦一个可迁移的用法，并同步到文档站的 snippet 引用。

## 验收

每个示例有明确主题、可独立运行、使用完整路径与当前 runtime API，并在 `just test-snippets` 或对应示例门禁下通过；文档不重复示例正文。

## 当前下一步

剩余迁移：docs/guide/components/std.md:33,37 仍引 examples/std/two_order.py 的 #std-1/#std-2 区域，docs/guide/components/std/03-record.md:3,41,43 与 docs/guide/components/plot.md:81,88,89,94 仍引 examples/std/plot_demo.py。这三个脚本（two_order.py、plot_demo.py、ss.py）不在 examples/catalog.toml 登记的 30 个脚本内（catalog 覆盖 core 14 + std 16），且前两者正被 docs 片段真实执行（cd docs && just test 的 18 个教学脚本含二者）。下一步选定替代脚本、改写正文片段，再删除两个旧脚本与 ss.py，最后复跑 cd docs && just test 与 cd packages/fly_ruler && just test-examples。

## 进展

- 2026-10-02：用户批准本轮接口、示例和构建计划；唯一教学代码池确定为 packages/fly_ruler/examples，保留两份现有文档教学代码，旧包内例子在对应替代审阅通过后重写或删除。
- 2026-10-02：提交 examples/catalog.toml 与 test_example_catalog.py，覆盖实际路径、类成员、运算符和类型契约，并按解析目标归属主题；审阅预览 build/reports/interface-review.md 已提供。现有 docs/examples/hybrid_recording.py、std_workflow.py 均运行通过，原稿和片段位置暂保持，等待目录确认。
2026-10-02：已根据 std 公共入口、rotation类方法、RecordSample与trim类型契约刷新catalog；内部实现叶文件及根聚合导入不再作为std覆盖目标。覆盖与路径校验2 passed，docs教学两脚本通过。
- 2026-10-02：本轮IM-46仅同步新core接口必要调用和引用；全面示例重写及既有首组审阅条件保持。
- 2026-10-02：仅同步已批准core重构涉及的构造、目标、运行描述与产物接口调用；覆盖目录按公开入口重新分类，移除已确认内部对象，登记目标、具名返回及批量模型契约。现有教学内容仅做必要调用迁移，首组审阅及剩余示例重写等待条件保持。
- 2026-10-02：公开接口分类与完整覆盖目录已交付build/reports/release-readiness/interface-review.md；当前1129公开路径、885去重对象/成员、18主题，现有catalog结构回归2通过。已请求明确目录确认，收到同意前不实施首组；候选旧脚本不冒充逐项执行证据。
- 2026-10-02：首组已交付：mainline/hybrid_system.py + examples/README.md；NumPy/CasADi/JAX CPU x64十步、continuous/输出时序、参数默认值与Recorder→Loader真实Parquet回读通过，strict mypy两脚本通过。迁入std/workflow有效内容；6个已交付脚本在自动清理临时目录中独立进程运行通过，fr-docs实际引用2脚本通过；生产构建和167页链接通过。已请求首组明确审阅同意，未重写剩余专题。
- 2026-10-02：旧docs/examples证据路径已更新为包内唯一教学源；CLI帮助、snippet提取、6份脚本隔离进程验证、静态类型和2项目录结构回归通过。独立只读审阅确认脚本、结果说明与正式片段一致。
- 2026-10-02：用户明确说“IM-24审核通过，你继续撰写”，首组等待条件解除。协调gpt-6-luna按互斥文件组继续专题；发行新方案另行grill讨论，不阻断已确认的示例工作。
2026-10-02：完成18主题逐对象证据映射（1129公开路径/885去重对象成员）；新增建模、数学、资源、编译/运行、原生/产物、扩展类型及std专题。catalog关联实际函数与测试，3项结构/引用回归通过；专题进程测试47通过/3项环境入口跳过，native及C++显式入口另已实跑通过。最终core strict与19份std示例类型检查通过；四模型128项回归通过。教学源发现并修复IM-58矩阵重塑及IM-59传递函数系数问题，未弱化断言。允许纯注释region片段标记，保留用户并行修改。
- 2026-10-02：本轮复核确认 catalog 只登记 30 个脚本，two_order.py、plot_demo.py、ss.py 三个旧脚本未登记但仍被 docs 片段执行（cd docs && just test 的 18 个教学脚本包含前两者）；迁移与删除保持未实施，未把主题存在当作逐对象证据。
