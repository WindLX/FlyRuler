---
id: IM-61
kind: work
group: workspace
title: 完成fly-ruler多平台验收与正式发行
status: in_progress
completion_note: null
completion_evidence: null
parent: IM-1
depends_on:
- IM-12
merged_from:
- IM-26
- IM-27
- IM-55
---

## 目标

统一接续原IM-26/27/55：收尾Python-only core/std发行与独立Graph/Plot工具分发，完成五平台真实验收，并在用户授权实际发布后核实账号条件、推送版本tag及发布PyPI/GitHub Release。共同版本保持0.1.0，Graph/Plot不进入Python wheel。

## 验收

Linux及其他四平台取得实际构建/隔离安装和工具数据/资源验证证据，准确报告未覆盖能力；Python包保留类型和全部模板，工具用户空间安装/升级/卸载有效。普通push/PR只校验，v版本tag先验收再发布。实际发布获用户授权且账号条件可用；上传后新环境安装可核。本地构建、静态工作流或未运行的平台均不等同于发布成功。

## 当前下一步

先完成IM-42相关正文命令收尾；Linux候选已验收（wheel2,524,290字节，六pip/uv环境及glibc2.28）。其他四平台托管CI尚未实跑；准备PyPI Trusted Publisher与GitHub pypi environment。用户尚未授权实际tag推送/上传，本轮不执行外部发布。

## 进展

### IM-26 — 验证其他四个平台的统一发行包

2026-10-01：构建与验收工作流已在主仓本地准备。本轮未推送、未运行托管 CI。

### IM-27 — 确认条件并正式发布fly-ruler

2026-10-01：发行元数据、MIT 与第三方声明及 Linux wheel 已准备，实际发布后置。

### IM-55 — 拆分Python包与Graph Plot工具发行流程

2026-10-02：用户明确要求Python包与Graph/Plot拆分，删除third-party并重新审视scripts。现有工具installer只复制本地产物；maturin可直接构建Python包。build_wheel.py和compile_tool.ts当前串联wheel与Deno工具构建，删除必须同步justfile/元数据/验收与CI。proto install-msfs.sh已有latest/version、用户安装、卸载及数据保留规范，Graph/Plot只借鉴必要子集。历史IM-10/11/12/36结论保留为旧发行范围证据，不冒充新流程验收。
用户已确认工程范围。Python core/std manylinux_2_28 wheel 完成 CPython 3.12/3.13/3.14 各自 pip/uv 六次隔离安装及 glibc 2.28 容器运行验收，压缩 2,524,291 字节、安装 7,505,206 字节，含 23 个模板。Graph/Plot 各自 just build 实际构建并验证前端与真实数据；POSIX 安装器 8 项 fixture 回归通过。用户要求删除 third-party 汇总与 NOTICE，已移除构建/安装/CI 对它们的依赖；依赖自身原有许可文件不改。证据：packages/fly_ruler/build/reports/python-release-split/final-evidence.json。其他平台工作流未实跑。
2026-10-02：主站文档已按新发行边界改写并过门禁——guide/installation.md（PyPI 主推 uv add fly-ruler，graph/plot 改为 GitHub 脚本安装）、quickstart.md 前提与入口、guide/components/graph.md 与 plot.md 的安装段，以及子仓 proto/fly_stick 的 PyPI 安装行；文档依赖 packages/fly_ruler/{graph,plot}/scripts/install.sh 的 --version/--prefix/--dir/--uninstall/--dry-run 参数面，改脚本需同步这三处文档。
最终源码另含IM-58矩阵重塑与IM-59 ss2tf修复；已重新构建到 dist/python-release-final/，保留旧候选。最终wheel压缩2,524,290字节、安装7,505,227字节，128项/23模板；sdist328,873字节/191项/23模板。六格与AlmaLinux8/glibc2.28运行完整通过（新增矩阵/姿态及传递函数系数断言，保留native/C++/bundle/batch/记录/SDK隔离）。证据：packages/fly_ruler/build/reports/python-release-final/final-evidence.json。已移除旧工具验收留下的HOME覆盖；Linux行为不变，其他平台仍未实测。
按Deno 2.9.7输出路径实现修正Windows临时可执行文件后缀，避免Deno追加.exe后找不到待移动文件；官方实现：https://raw.githubusercontent.com/denoland/deno/v2.9.7/cli/tools/compile.rs。无NOTICE要求；脚本卸载dry-run保持文件，八项fixture回归通过。
2026-10-02：普通push/PR只执行工作区校验；v版本tag验证统一版本后构建Python wheel/sdist及独立工具压缩包，PyPI Trusted Publishing与同次GitHub Release发布配置已准备。最新Linux两工具重新构建成功。无tag/push/upload；非Linux工作流和PyPI账号配置未实测。正文旧命令同步归IM-42，保留用户并行编辑。
最新Linux工具二进制再次完成临时目录smoke：Graph首页/health和真实artifact /api/system非空blocks通过；Plot首页/catalog及真实Parquet结构（两个batch）通过。之前真实Parquet曲线查询已通过，本次未重写用户数据或二进制。最终窄回归19项通过（catalog、authoring、extension、package contract、installer）。
2026-10-02：按用户要求合并IM-26/27/55，保留三份来源正文和证据，源条目自动归档。协调者复核当前范围、继承依赖IM-12和已完成/未实测状态，统一目标与验收后清除聚合待复核标记。

## 历史进展
