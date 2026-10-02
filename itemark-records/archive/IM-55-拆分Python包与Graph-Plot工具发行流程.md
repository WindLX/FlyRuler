---
id: IM-55
kind: work
group: workspace
title: 拆分Python包与Graph Plot工具发行流程
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-1
merged_into: IM-61
---

## 目标

按用户新方向使fly-ruler wheel只发行core/std与原生扩展；Graph/Plot改为独立二进制，通过用户空间安装/卸载脚本分发。清理与旧四件套wheel捆绑有关的third-party目录和冗余构建scripts，重新准备简洁CI/CD及对应说明。

## 验收

用户确认tag/版本与发布范围后实施；Python wheel不含两工具，保持类型与全部模板，隔离安装通过。两工具产物/必要运行资源完整，安装/升级/卸载只作用于用户空间，必要许可随各实际产物交付。CI构建验收及发布职责清楚，所有未实测平台准确记录。

## 当前下一步

等待IM-42的正文旧命令引用同步；本地Python发行验收已完成，工具安装器与Linux资源/数据验收通过。实际发布前由用户配置PyPI Trusted Publisher及GitHub pypi environment并审阅产物；不在本轮执行tag、推送或上传。

## 进展

2026-10-02：用户明确要求Python包与Graph/Plot拆分，删除third-party并重新审视scripts。现有工具installer只复制本地产物；maturin可直接构建Python包。build_wheel.py和compile_tool.ts当前串联wheel与Deno工具构建，删除必须同步justfile/元数据/验收与CI。proto install-msfs.sh已有latest/version、用户安装、卸载及数据保留规范，Graph/Plot只借鉴必要子集。历史IM-10/11/12/36结论保留为旧发行范围证据，不冒充新流程验收。
用户已确认工程范围。Python core/std manylinux_2_28 wheel 完成 CPython 3.12/3.13/3.14 各自 pip/uv 六次隔离安装及 glibc 2.28 容器运行验收，压缩 2,524,291 字节、安装 7,505,206 字节，含 23 个模板。Graph/Plot 各自 just build 实际构建并验证前端与真实数据；POSIX 安装器 8 项 fixture 回归通过。用户要求删除 third-party 汇总与 NOTICE，已移除构建/安装/CI 对它们的依赖；依赖自身原有许可文件不改。证据：packages/fly_ruler/build/reports/python-release-split/final-evidence.json。其他平台工作流未实跑。
2026-10-02：主站文档已按新发行边界改写并过门禁——guide/installation.md（PyPI 主推 uv add fly-ruler，graph/plot 改为 GitHub 脚本安装）、quickstart.md 前提与入口、guide/components/graph.md 与 plot.md 的安装段，以及子仓 proto/fly_stick 的 PyPI 安装行；文档依赖 packages/fly_ruler/{graph,plot}/scripts/install.sh 的 --version/--prefix/--dir/--uninstall/--dry-run 参数面，改脚本需同步这三处文档。
最终源码另含IM-58矩阵重塑与IM-59 ss2tf修复；已重新构建到 dist/python-release-final/，保留旧候选。最终wheel压缩2,524,290字节、安装7,505,227字节，128项/23模板；sdist328,873字节/191项/23模板。六格与AlmaLinux8/glibc2.28运行完整通过（新增矩阵/姿态及传递函数系数断言，保留native/C++/bundle/batch/记录/SDK隔离）。证据：packages/fly_ruler/build/reports/python-release-final/final-evidence.json。已移除旧工具验收留下的HOME覆盖；Linux行为不变，其他平台仍未实测。
按Deno 2.9.7输出路径实现修正Windows临时可执行文件后缀，避免Deno追加.exe后找不到待移动文件；官方实现：https://raw.githubusercontent.com/denoland/deno/v2.9.7/cli/tools/compile.rs。无NOTICE要求；脚本卸载dry-run保持文件，八项fixture回归通过。
2026-10-02：普通push/PR只执行工作区校验；v版本tag验证统一版本后构建Python wheel/sdist及独立工具压缩包，PyPI Trusted Publishing与同次GitHub Release发布配置已准备。最新Linux两工具重新构建成功。无tag/push/upload；非Linux工作流和PyPI账号配置未实测。正文旧命令同步归IM-42，保留用户并行编辑。
最新Linux工具二进制再次完成临时目录smoke：Graph首页/health和真实artifact /api/system非空blocks通过；Plot首页/catalog及真实Parquet结构（两个batch）通过。之前真实Parquet曲线查询已通过，本次未重写用户数据或二进制。最终窄回归19项通过（catalog、authoring、extension、package contract、installer）。
