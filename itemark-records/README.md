# Itemark 记录

`itemark-records/` 保存 FlyRuler 的关键事实、术语索引和工作状态。正式文档负责完整解释，源码、配置与测试负责证据，这里只保留能解释系统组织方式的摘要条目，并用来源链接指回证据位置。

条目分成三类，类型与域声明在根 [`itemark.toml`](../itemark.toml)：

- `fact`：架构级事实。只有能解释组织方式、核心思想或关键约束的内容才值得记录；必需 `## 事实陈述`，字段包括 `source`、`source_kind` 和 `verification`。
- `term`：术语。只写一句 `## 定义`，同一概念只保留一条，别名放进 `aliases`，不设数量配额。
- `work`：工作事项。必需 `## 目标` 与 `## 验收`，用父事项组织独立验收的子项。

## 怎样记录

新增前先查重：

```bash
itemark search <关键词>
```

再按根 `itemark.toml` 声明的域添加：

```bash
itemark add --kind fact|term|work --group <域>
```

`--group` 取该文件声明的子仓或子系统域（`workspace`、`core`、`std`、`rl`、`proto`、`px4`、`stick`、`quad`、`gtm`、`f16`、`evtol`、`plot`、`graph`、`docs`、`viz`）。

写作要求：

- `fact` 的 `source` 写仓库相对可核路径、`官方:` 前缀或 `http(s)://` 链接；来源尚未落实时用 `source_kind = "待核"` 和 `verification = unverified`。
- 细节留在正式参考与源码里，不把全部 API 抄进事实库。
- `work` 沿用模板的字段与状态，把目标、验收、下一步、实际进展和证据分开写，计划与实跑分开写。
- 用户审阅门必须有明确同意才能通过。

## 怎样接手工作

```bash
itemark summary    # 查看父事项与下一步
itemark check      # 检查字段、关系与完成依据
```

先读汇总里的父事项名与下一步，再打开对应 work 的验收、依赖和最近进展；沿着来源链接阅读正式文档或实现，确认当前阶段和未决问题后再动手。工作状态以 Itemark 为准，不在其他文档里复制一份。

记录由人工维护，不引入另一套摘要系统，也不堆放大规模源码清单。
