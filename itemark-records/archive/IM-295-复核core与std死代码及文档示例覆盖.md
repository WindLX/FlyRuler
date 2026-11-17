---
id: IM-295
kind: work
group: core
title: 复核core与std死代码及文档示例覆盖
status: done
completion_note: 完成core/std死代码与规范复核、生成求解器导入修复和公开示例整理；用户/开发者/API与44个教学源索引同步，实际可用环境验收通过，ROS2和人工维护边界已明确交接。
completion_evidence: |-
  2026-11-13复核范围为core/std全部175个生产Python模块、301个显式导出项及44个受维护教学源，并盘点正式用户/开发者/API文档、示例索引和下游引用。公开能力、协议类、Pydantic/JAX装饰器回调与生成源码依赖按真实合同保留，没有用文本引用数直接判死代码。

  清理4个已被PEP695局部泛型遮蔽的TypeVar（targets.ArrayT/NameT、runtime.variable.ArrayT、runtime.loading.ArrayT），内联native生成中两个单次一行取值helper；内部事件级别/状态类型私有化，同包引用归并。线性求解器并非死代码：新行为用例先复现生成import指向旧build_linear_solver的ImportError；实现归并到_numeric.casadi，删除旧codegen/casadi/linalg.py，生成import改为共享数值叶子。实际值与SX Jacobian验收通过，不改变算法、目标格式或加入旧路径shim。

  示例authoring改用公开DSL、配置式定义与层级句柄，移除私有_collect_assets与手工PyIrBuilder，保留18路数值及Signal元数据验收；types_contracts改从公开api.types取句柄。compiler.compile的结果改称target_program，prepare结果与执行实例区分；更新旧rebuild/cache_policy注释。全部82个公开fr.math方法在教学源中有显式调用。示例README补齐3个漏项，44个源文件全部可定位，纯计算/静态类型专题不再被声称都有CLI参数。

  正式用户文档改用公开artifacts.save/read_program/read_target，修正System.build的ModelDeclaration交接、目标请求targets.casadi、NumPy常量与Signal的区别及无store临时缓存。开发文档修正prune_unused归目标身份、工具链探测、源码目录与模块职责。历史16/17设计完整归档到archive/legacy-docs/core，退出站点导航/搜索/构建/示例；当前体系由19-system-architecture及各实现章节说明。术语IM-259/260/271/272的source更新到当前架构；IM-246/264历史完成证据更新归档定位。

  实际验证：相关CasADi hybrid/线性求解/事件与非法call行为12通过（/tmp/audit-cleanup-behavior.log）。全教学验收最终63通过、3显式环境skip（/tmp/audit-examples-delivery.log）；改名后的直接执行/工具/主线25通过（/tmp/audit-final-renames.log）；native完整教学真实构建运行1通过（/tmp/audit-native-example.log），C++教学真实构建1通过（/tmp/audit-cpp-example.log）。因此只剩PX4实际SITL构建的环境skip，静态types_contracts随mypy验收而非仿真主程序。新authoring定点2通过，18路数值保持。没有重新执行无变化的完整core数学慢套件或Rust单元测试。

  根check-packages/check-models/check-toolkit通过（/tmp/audit-packages.log、audit-models.log、audit-toolkit.log）；最终core109+core教学23、std125+std教学21配置类型与Ruff门禁通过（/tmp/audit-core-delivery.log、audit-std-delivery.log）。文档全just test通过：生产构建、格式/类型、链接/正文/API/docstring、图示裁切、30个正式引用教学片段实际运行且失败0、API漂移（/tmp/audit-docs-delivery.log）；最后纯文字说明更新后just check和_drift再次通过（/tmp/audit-docs-last-check.log）。API只由docs/just api生成。未增加配置文本测试、迁移自动化工具或新的过程文档。

  边界：ROS2仓按用户此前要求不改。只读发现其python/fly_ruler_ros2/cli.py仍从model.program导入TargetProgram，已在IM-133交给用户修复及验收；根ROS2文档已按实际read_target/read_program调用更新。包AGENTS仍有空__all__的旧解释，遵循人工维护边界未改，当前代码和CONTRIBUTING规范均不使用空列表。没有做PX4 SITL、Windows或GPU实机验收；历史版本性能复现中的旧git show路径保留版本上下文。工作区原有改动保留，本轮没有提交/推送。
---

## 目标

复核本轮重构后的core/std生产代码、公开导出、用户/开发者/API文档及受维护示例；确认消费者后清理死代码，修复命名、引用、导出与注释规范问题。ROS2继续排除，保留既有未提交改动。

## 验收

删除仅以实际无消费者为依据，不误删公开能力、动态生成源码依赖或协议实现；受影响行为验收和全部core/std教学示例通过；用户/开发者/API及示例清单与当前接口一致，报告明确的平台或可选依赖限制。

## 当前下一步

等待用户审查本轮未提交更改；ROS2旧TargetProgram导入交IM-133由用户恢复该仓工作时处理；PX4实机构建待明确环境，不扩大本轮范围。

## 进展

2026-11-13复核范围为core/std全部175个生产Python模块、301个显式导出项及44个受维护教学源，并盘点正式用户/开发者/API文档、示例索引和下游引用。公开能力、协议类、Pydantic/JAX装饰器回调与生成源码依赖按真实合同保留，没有用文本引用数直接判死代码。

清理4个已被PEP695局部泛型遮蔽的TypeVar（targets.ArrayT/NameT、runtime.variable.ArrayT、runtime.loading.ArrayT），内联native生成中两个单次一行取值helper；内部事件级别/状态类型私有化，同包引用归并。线性求解器并非死代码：新行为用例先复现生成import指向旧build_linear_solver的ImportError；实现归并到_numeric.casadi，删除旧codegen/casadi/linalg.py，生成import改为共享数值叶子。实际值与SX Jacobian验收通过，不改变算法、目标格式或加入旧路径shim。

示例authoring改用公开DSL、配置式定义与层级句柄，移除私有_collect_assets与手工PyIrBuilder，保留18路数值及Signal元数据验收；types_contracts改从公开api.types取句柄。compiler.compile的结果改称target_program，prepare结果与执行实例区分；更新旧rebuild/cache_policy注释。全部82个公开fr.math方法在教学源中有显式调用。示例README补齐3个漏项，44个源文件全部可定位，纯计算/静态类型专题不再被声称都有CLI参数。

正式用户文档改用公开artifacts.save/read_program/read_target，修正System.build的ModelDeclaration交接、目标请求targets.casadi、NumPy常量与Signal的区别及无store临时缓存。开发文档修正prune_unused归目标身份、工具链探测、源码目录与模块职责。历史16/17设计完整归档到archive/legacy-docs/core，退出站点导航/搜索/构建/示例；当前体系由19-system-architecture及各实现章节说明。术语IM-259/260/271/272的source更新到当前架构；IM-246/264历史完成证据更新归档定位。

实际验证：相关CasADi hybrid/线性求解/事件与非法call行为12通过（/tmp/audit-cleanup-behavior.log）。全教学验收最终63通过、3显式环境skip（/tmp/audit-examples-delivery.log）；改名后的直接执行/工具/主线25通过（/tmp/audit-final-renames.log）；native完整教学真实构建运行1通过（/tmp/audit-native-example.log），C++教学真实构建1通过（/tmp/audit-cpp-example.log）。因此只剩PX4实际SITL构建的环境skip，静态types_contracts随mypy验收而非仿真主程序。新authoring定点2通过，18路数值保持。没有重新执行无变化的完整core数学慢套件或Rust单元测试。

根check-packages/check-models/check-toolkit通过（/tmp/audit-packages.log、audit-models.log、audit-toolkit.log）；最终core109+core教学23、std125+std教学21配置类型与Ruff门禁通过（/tmp/audit-core-delivery.log、audit-std-delivery.log）。文档全just test通过：生产构建、格式/类型、链接/正文/API/docstring、图示裁切、30个正式引用教学片段实际运行且失败0、API漂移（/tmp/audit-docs-delivery.log）；最后纯文字说明更新后just check和_drift再次通过（/tmp/audit-docs-last-check.log）。API只由docs/just api生成。未增加配置文本测试、迁移自动化工具或新的过程文档。

边界：ROS2仓按用户此前要求不改。只读发现其python/fly_ruler_ros2/cli.py仍从model.program导入TargetProgram，已在IM-133交给用户修复及验收；根ROS2文档已按实际read_target/read_program调用更新。包AGENTS仍有空__all__的旧解释，遵循人工维护边界未改，当前代码和CONTRIBUTING规范均不使用空列表。没有做PX4 SITL、Windows或GPU实机验收；历史版本性能复现中的旧git show路径保留版本上下文。工作区原有改动保留，本轮没有提交/推送。

## 历史进展
