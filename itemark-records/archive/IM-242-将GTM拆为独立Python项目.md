---
id: IM-242
kind: work
group: gtm
title: 将GTM拆为独立Python项目
status: done
completion_note: 独立化保留；按用户后续要求切换本地 fly-ruler editable 并同步环境。
completion_evidence: models/fr_gtm/pyproject.toml、uv.lock；uv sync --locked 与 uv lock --check 通过；实际导入 core/std 均指向 packages/fly_ruler/python，sys.prefix 为 GTM/.venv。
---

## 目标

将 models/fr_gtm 作为独立 uv/Python 项目，Git 继续由主仓管理。2026-11-05 用户后续要求暂时改用本地 packages/fly_ruler editable 依赖，保留 GTM 独立锁文件及环境。

## 验收

GTM 有独立锁文件和虚拟环境；当前 fly-ruler 来源为 ../../packages/fly_ruler editable；根 workspace 不重新纳入 GTM。已有发行包构建验收见进展；模型重构、现有测试错误、文档迁移不在本次范围。

## 当前下一步

已由IM-244继续完成Git拆分及公开fly-ruler0.1.7依赖；此记录保留2026-11-05本地editable阶段的历史验收。

## 进展

2026-11-05：固定远程fly-ruler==0.1.6及JAX extras，移除workspace source映射，生成本地uv.lock/.venv并安装；根锁文件删除GTM，根fmt/check-models/test-models移除GTM。更新独立使用说明与目录规则。uv sync --locked、just build、两份锁文件校验、独立环境SDK来源、wheel/sdist气动资源及wheel依赖检查通过；git diff --check通过。未运行模型check/test或根四组完整校验，现有模型错误按用户要求自行处理；文档与CI现有静态源码收录保持不变。
2026-11-05 用户调整依赖来源：GTM 暂用本地 packages/fly_ruler editable，取消远程版本固定；同步 README 与目录规则，保留之前独立化边界。
本地来源调整验收：uv sync --locked、uv lock --check 通过；core/std 实际导入路径指向本地 packages/fly_ruler/python，GTM 仍使用自己的 .venv。未运行模型检查/测试。

## 历史进展
