---
id: IM-42
kind: work
group: workspace
title: 收敛根justfile的命令与注释
status: done
parent: IM-1
completion_note: 根与 fly_ruler justfile 已按平铺风格收敛：公开 version、set-version、test-python-one、test-examples，保留 _check-*/_test-python/_test-rust 等内部依赖；docs 正文与包内 AGENTS.md 的命令引用已全部同步，版本入口接入根 check-versions 与 CI。
completion_evidence: 命令扫描：15 个 justfile / 121 个 recipe，docs 内 568 处 just<name> 引用 0 失效（仅 archive/legacy-docs 保留 5 处历史引用，不在门禁范围）；cd docs && just check EXIT=0、just test EXIT=0；packages/fly_ruler just check EXIT=0、just test-examples EXIT=0（47 passed/3 skipped）、just --list 可见 12 个公开入口；根 just check-versions EXIT=0（0.1.0/0.4.0/0.1.2 三包一致）。
---

## 目标

按用户追加要求将根与 fly_ruler justfile 简化为 proto/stick 式平铺命令，取消 private 分组，完善每项中文说明；保留四项根 check/test 分组及 SDK/viz 显式入口，同步新 Python/tool 拆分发行范围和命令引用。

## 现状

根与包命令已平铺、取消 private 属性并补充用途、前提、范围与产物说明；Python 包检查与工具分组分别执行。仍需核对文档/规范/CI引用和最终相关检查，不沿用旧四件套发行证据宣布完成。

## 验收

标准入口与中文命令说明清楚；根四个check分组、对应test分组通过，pre-commit依赖展开覆盖相同范围；root/包级规范、README、CI引用同步，五平台仅构建验收并保存产物。

## 当前下一步

已完成。

## 进展

- 2026-10-02：root与包级justfile已收敛标准/分组入口，窄入口保持可直接调用并隐藏，SDK/viz显式选择；CI加入示例与生成器/漂移检查，五平台构建继续只保存产物。check-packages/models/toolkit与test-packages（Rust215、Python826/4跳过、示例6、RL36）、test-models128、Graph20与Plot7/24均通过；文档完整门禁正在最终收尾。
用户新增约束：justfile 不需要 private 分组，中文注释应完整。已落实到根与 fly_ruler 命令；通过 just --list 检查可见帮助内容。
2026-10-02：root与包justfile全部平铺可见，取消private/下划线隐藏命令，补全中文用途、前提、范围、产物说明。四check分组通过；test-packages Rust215、Python833/4跳过、示例47/3跳过、RL36；test-models128；Graph20/Plot7+24/安装器8；文档最新完整门禁通过（226页、16单测、18图示与18教学脚本、API/docstring缺口0、生成漂移通过）。后续新增ss2tf2项及catalog引用测试另通过，最新check-packages再次通过。
2026-10-02进展核对发现包justfile在工程提交后有用户/并行修改：部分配方改为下划线名称，但check/test依赖仍引用旧名称。当前just --list实测失败：recipe check has unknown dependency check-rust。原先门禁通过针对已提交快照，不代表当前并行修改后的文件通过；保留修改，需同步依赖及调用引用后再验收。
用户确认下划线配方名是其主动修改，并授权同步管理调用。已保留全部新名称，更新check/test依赖到_check-*/_test-*；根仍通过标准check/test转发，无需兼容别名。同步包/core/std规范中的窄入口名称，人工自查条目与23/17/17行上限。根与包just --list、pre-commit dry-run通过；实际just check-packages的Rust fmt/clippy与core lint通过，随后被并行新增region注释格式阻断（8份core示例），保留注释未自动格式化。
只读核验region门禁：30份带region的core/std/模型脚本经Ruff内存格式化后Python AST及region名称保持一致，其中28份需要格式化；未写入工作区。安装的VitePress 2.0.0-alpha.20 region匹配允许前导空白，抽取后dedent，因此应使标记随Python代码块缩进并保持成对名称，而非顶格放置；无需关闭格式门禁或整体排除examples。
