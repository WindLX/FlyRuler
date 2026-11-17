---
id: IM-294
kind: work
group: core
title: 审查并统一core与std的Python代码规范
status: done
completion_note: 完成core/std本轮规范整理与Backend模块合并。用户明确同意保留生成源码依赖的既有入口，交接IM-287随目标格式迁移处理；其余命名、导入、导出、数据对象和注释已整理。按用户最新规则删除所有空__all__，同步规范与API，不自动提交或恢复架构实施。
completion_evidence: packages/fly_ruler/python/fly_ruler_core/backends.py; packages/fly_ruler/python/fly_ruler_core/operators/; packages/fly_ruler/python/fly_ruler_std/runtime/loop/; docs/dev/python-module-conventions.md; CONTRIBUTING.md; docs/dev/components/core/18-integrator.md; packages/fly_ruler/tests/core/test_operation_events.py; packages/fly_ruler/tests/std/runtime/test_record_metadata.py; /tmp/fr-standards-core-behavior.log; /tmp/fr-standards-final-adapters.log; /tmp/fr-standards-closed-surface.log; /tmp/fr-standards-compat.log; /tmp/fr-standards-packages-final-candidate.log; /tmp/fr-empty-all-docs-final.log; /tmp/fr-empty-all-render.log
---

## 目标

暂停IM-287及后续架构实施，依据docs/dev/python-module-conventions.md和python-data-models.md系统审查并整理fly_ruler_core、fly_ruler_std的命名、公开边界、导入、__all__、数据对象和注释。先合并只剩Backend配对描述的backend_spec.py到backends.py，协议继续归codegen/runtime，不新增转发层。

## 验收

- Backend在backends模块唯一实现，旧backend_spec路径删除，直接调用者、文档和类型验收同步。
- 公开入口静态__all__放在导入之后、主体之前，私有实现不声明导出；不通过扩大__all__把内部helper变为公开接口。
- 同一功能包单点相对导入，跨职责绝对导入，无多点相对/星号/sys.path修复；局部导入保留真实阶段或可选后端条件。
- 内部名称、辅助代码位置、注释及数据对象按实际职责审阅，不机械创建包装层、不批量用通用摘要填充docstring；不为统一形式转换全部Pydantic或冻结运行状态。
- 同步实际消费者与API生成结果，保留真实行为验收，不加配置文本测试；已有IM-285/286改动与用户ROS2修改不覆盖，不自动提交、推进IM-287或实现IM-293。

## 当前下一步

本轮已完成，变更保留未提交，等待用户审查或提交指示。架构推进继续暂停；IM-287接收生成运行入口与目标格式共同迁移的明确交接，未经用户恢复不开始实施。

## 进展

2026-11-13：已把Backend的唯一实现合入backends.py，删除backend_spec.py；生成/运行协议各留所属模块，移除backends重复的协议/ArtifactDraft导出并同步实际消费者。按职责簇整理core/std内部helper、瞬态分析类型与实现常量的私有命名；保留公开输入/返回类型的正式名字。统一同包相对/跨职责绝对导入、顶部__all__及实现叶模块空导出；算子实现从入口移至_registry，资源类型移至轻量_types，消除实现反向引用入口。无捕获的嵌套helper和无状态staticmethod移至所属模块，普通标准库依赖提升至顶部，保留可选后端与阶段隔离的真实局部导入。补齐生产模块/类/函数的职责和维护语义，翻译英文摘要；审阅Pydantic与dataclass用途，不机械互换。Backend/BackendRuntime选项、事件细节和任务依赖序列固定快照；循环开放状态改object并用显式离散模型Protocol承载调用契约，移除无意义TaskFn别名及TrimSpec空validator。记录元数据不再把未知对象静默字符串化，增加真实回归。删除test_public_exports.py中三条纯导出清单断言，行为验证由循环/环境/记录/Graph/Plot与扩展示例承担。用户ROS2和独立模型仓未改，未提交。
补充完成构造器None返回、线性化validator的Self返回及Dryden闭包Signal输入/双向量返回注解。最终候选check-packages通过（core strict 108模块、core示例23、std125与示例21）；docs check及API漂移通过。末次Dryden5通过，轻量无引擎查看1通过。保留旧生成运行依赖接口的兼容样本已在当前候选真实运行。源文件、测试和文档修正均未提交。生成运行接口命名选择仍等待用户回复，因此本事项不标记全部完成。
用户补充确定：没有对象导出就不写__all__，不保留空列表占位。已删除core/std空导出声明，同步CONTRIBUTING、Python模块规范与integrator开发者说明；有实际公开对象的非空__all__仍置于顶部。现有API生成器已区分无显式对象导出与导航包，无需修改扫描逻辑。

## 待确认的生成运行接口命名

2026-11-13用户已确认：本轮保留生成源码直接引用的既有入口，随目标产物格式迁移再统一私有命名。包括稀疏矩阵与CasADi/JAX插值工厂；不让当前已保存目标因本轮规范整理失效。CLI main等由已安装命令引用的入口也按真实调用契约保留。此项已解决，不再等待用户答复。

## 验收证据

core核心行为组128通过（62.23s）；私有执行适配与真实C++/native/pipeline定点26通过（14.60s）；std/runtime与扩展示例首组125通过、1条纯导出清单断言失败：取消不必要的TaskFn公开导出后，按测试治理删除三条重复清单断言；其余真实行为保留。最终相关表面组50通过、准备/Graph/Plot/循环/记录/低空Dryden组55通过（5.23s）；Dryden单独5通过；最终无执行引擎的轻量检查1通过（0.22s）。从b007ccd独立导出未整理前的NumPy稀疏与JAX cubic目标，当前候选直接绑定并得到[4,9]和2.25，证明保留生成运行入口的必要性及当前兼容结果，日志/tmp/fr-standards-compat.log。root just check-packages最终通过；docs just check与API漂移通过、API渲染11通过。定位扫描显示缺失模块/函数注释、__all__缺失/位置、星号/多点相对导入、同包绝对导入均无剩余定位项；该扫描不是行为验收或语义完整性证明。4处BaseException分别是声明作用域异常清理和线程异常交接，保持原异常传播，不为消除计数破坏恢复路径。未跑完整模型轨迹、GPU、Windows实机构建或ROS2。完整日志为/tmp/fr-standards-*.log。
按用户最新规则删除core/std共96处空__all__，非空公开声明保留；API仍为core31页/std21页。Ruff通过、API渲染11通过、root just check-docs全通过及git diff --check通过。只改变导出声明与规范说明，复用本轮已有数值/保存恢复/旧目标兼容证据，不重复慢测。
