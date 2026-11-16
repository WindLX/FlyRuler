---
id: IM-311
kind: work
group: workspace
title: 本地门禁并手动发布fly-ruler0.3.1
status: done
completion_note: fly-ruler0.3.1已手动正式发布GitHub与PyPI，Linux manylinux2.28/Windows AMD64 wheel及sdist三附件核对通过。发行源码b7ec83d、下游同步提交及不可变标签v0.3.1指向3963108；Windows为交叉构建/静态验收。根pre-commit首轮2422项Python与233项Rust通过、1项旧导入前提失败，修正后Graph20项及全部剩余门禁通过，复用无变化慢测。最终产物及官方PyPI独立安装、fr-docs无Node启动/页面/退出验收通过；模型/ROS2正式依赖与锁/独立环境已切换0.3.1。
completion_evidence: 公开GitHub https://github.com/WindLX/FlyRuler/releases/tag/v0.3.1 （release id446733423，draft=false/prerelease=false/latest），PyPI https://pypi.org/project/fly-ruler/0.3.1/ 。v0.3.1源码39631083a24e64809a7ea971effe6aaabb528a03，包代码与b7ec83d完全一致；GTM217635a已推送并由根gitlink引用。三附件名称/大小：Linux14237516字节、Windows13939959字节、sdist11477046字节；/tmp/fr031-final-sizes.json、/tmp/fr031-pypi-published.json、/tmp/fr031-github-public-check.json一致。根门禁/tmp/fr031-pre-commit.log、Graph修正/tmp/fr031-graph-contract-test.log、全部余项/tmp/fr031-package-gates-rest.log与/tmp/fr031-pre-commit-rest.log；Linux最终完整release验收/tmp/fr031-final-linux-acceptance/evidence.json、GLIBC2.28/tmp/fr031-final-manylinux-abi/evidence.json、Windows库存/PE /tmp/fr031-final-windows-inventory.json与/tmp/fr031-final-windows-pe.log、sdist重建/安装行为/tmp/fr031-final-sdist-rebuild.log与/tmp/fr031-final-sdist-acceptance-ready.log。官方PyPI无缓存独立安装/tmp/fr031-pypi-install.log，fr-docs实际CLI/4页面/JS/404/SIGINT退出0/无Node /tmp/fr031-pypi-check/evidence.json；十步模型/RecorderLoader/Graph CLI/Plot XY/Docs六入口、搜索字体图片 /tmp/fr031-published-acceptance.log。GitHub公开Linux附件下载并通过库存检查/tmp/fr031-github-download-inventory.json。版本tag同源check --expect通过/tmp/fr031-tag-version-check.log，远程refs/tmp/fr031-published-refs.txt，发行源码Actions查询[] /tmp/fr031-actions.json。下游锁/环境/14、9、5项行为分别/tmp/fr031-{gtm,flexop,ros2}-{lock,sync,test}.log。
---

## 目标

按用户授权发布fly-ruler v0.3.1：版本入口统一更新，执行根pre-commit；本地构建Linux x86_64 manylinux2.28和Windows x86_64 wheel及sdist，手动发布GitHub与PyPI，不触发Actions，不做Windows宿主/VM验收。发布后将模型与ROS2正式依赖/锁切换到0.3.1。

## 验收

本轮顶层公开面与Graph内联默认值修复进入最终包，版本一致；Linux最终wheel独立安装、数值/native/C++/网页与fr-docs启动验收，manylinux2.28符号检查；Windows交叉构建与归档/PE检查；sdist检查与重建验收。明确源码提交和不可变tag，GitHub/PyPI三附件与验收候选一致，官方PyPI独立安装通过。凭据由标准工具使用既有配置，不人工读取。保护ROS2与FLEXOP并行修改，不提交其无关内容。

## 当前下一步

0.3.1发布及验收完成，后续记录跟随main提交；v0.3.1标签不移动。用户升级后重启已有Graph/Plot/Docs服务并刷新浏览器。ROS2与FLEXOP的既有未提交工作保留在所属仓，不纳入core发行提交。

## 进展

2026-11-16：官方PyPI0.3.1预检404，远程v0.3.1标签及GitHub Release不存在。通过just set-version统一六处版本为0.3.1，uv/pnpm锁与根check-versions通过；预备发行提交使用skip-ci并在标签workflow排除v0.3.1。共享开发环境已同步0.3.1；根pre-commit已启动，静态检查与233项Rust单测通过，Python行为回归进行中。
2026-11-16：Graph/Plot已重建并通过既有prepare_web暂存，Docs复用本次pre-commit已构建的同版本站点再暂存。Linux manylinux容器旧缓存归root所有，已仅修正该构建target目录的归属后以宿主UID构建成功。Windows交叉构建、包库存、AMD64 PE与python3.dll stable-ABI检查通过；sdist库存通过。Linux最终wheel隔离release profile与sdist重建验收进行中。
2026-11-16：为使0.3.1文档快照包含下游新的最低版本要求，已更新共享模型、GTM/FLEXOP/ROS2依赖声明及当前说明；独立锁暂待正式PyPI版本可用后解析。相关文档重建与链接/API/docstring/漂移通过，并重新封装最终三附件。最终Linux release profile含NumPy/CasADi/JAX/native/batch/C++、保存恢复、网页与30模板通过，最终manylinux ABI最高GLIBC2.28；最终Windows库存/AMD64 PE/python3.dll通过。每个wheel1240个Python/类型/模板/网页文件直接比对当前发行输入一致，无额外hash。Twine元数据check三附件通过。
2026-11-16：最终候选三附件大小为Linux14237516字节、Windows13939959字节、sdist11477046字节，均低于默认PyPI上限；证据/tmp/fr031-final-sizes.json。最终sdist已重建wheel；首次验收命令未将独立环境bin加入PATH导致找不到fr-graph，仅修正本次验收PATH并改用新工作目录重试，不改业务代码。最终源码库存/tmp/fr031-final-source-inventory.json、Windows PE/tmp/fr031-final-windows-pe.log、Linux release profile/tmp/fr031-final-linux-acceptance/evidence.json、ABI/tmp/fr031-final-manylinux-abi/evidence.json。完整根pre-commit持续运行，目前无失败。
2026-11-16：根pre-commit初轮静态校验及233项Rust通过；Python2422项通过、1项失败（23分15秒）。唯一失败是std Graph旧测试要求导入时完全没有Rust/NumPy，与IM-309已确定的默认顶层加载前提冲突。仅更新该测试：先加载公开入口，再拦截新增引擎并验证磁盘拓扑读取无CasADi/JAX/运行提供者；业务代码与发行产物不变。保留2422项有效证据，定向复验Graph后续跑发行/示例和模型/工具/文档/CI剩余门禁，不重跑已通过数值矩阵。
2026-11-16：旧Graph导入契约修正后该文件20项通过；std静态/类型通过。复用初轮2422项Python与233项Rust有效结果，补全发行工具50项、示例66项（3项显式环境skip，native/C++已在最终wheel验收，PX4不在本次平台范围）、quad/F16/eVTOL53/27/6项、Graph40单元+10浏览器、Plot17单元+5浏览器、文档21单元/图示/32教学脚本/API漂移及CI14项，全部通过。证据/tmp/fr031-pre-commit.log、/tmp/fr031-graph-contract-test.log、/tmp/fr031-package-gates-rest.log、/tmp/fr031-pre-commit-rest.log。最终sdist重建安装后十步与Graph/Plot/Docs真实服务/CLI通过（/tmp/fr031-final-sdist-acceptance-ready.log）。门禁后两wheel的Python/类型/模板/网页与最终输入仍逐文件一致。
2026-11-16：发行源码提交b7ec83d已推送main（skip-ci）。Twine通过既有.pypirc直接上传正式PyPI成功，未读取或输出凭据；公开https://pypi.org/project/fly-ruler/0.3.1/，官方JSON三附件名称/大小与最终候选一致（/tmp/fr031-pypi-published.json、/tmp/fr031-pypi-upload.log）。独立Python3.12从官方PyPI无缓存按包名安装，core/std/docs来自site-packages且无direct_url；fr-docs --version、无Node启动、四页面/JS/404/SIGINT退出0通过（/tmp/fr031-pypi-install.log、/tmp/fr031-pypi-check/evidence.json）。GTM/FLEXOP/ROS2锁均从0.3.0升级至正式0.3.1，日常独立环境已同步，定向14/9/5项通过；不替换为本地源码。
2026-11-16：官方PyPI独立安装后补跑真实十步、Recorder/Loader、Graph CLI/网页、Plot二进制XY和Docs六入口/深层页/搜索字体图片/CLI通过，证据/tmp/fr031-published-acceptance.log。GTM迁移与正式0.3.1依赖提交217635a并推送其main；根仓将记录该可获取gitlink。ROS2保留既有未提交业务/学习内容，仅本地迁移与依赖/锁同步；FLEXOP保留用户inspect_model图形修改与独立仓边界。
2026-11-16：v0.3.1标签已创建并推送，GitHub先草稿上传三附件并核对uploaded/名称/大小后发布正式latest；公开tag API和最新版本API复核通过。精确发行提交Actions查询为空，未触发Actions。已从GitHub公开下载Linux wheel并核验库存，PyPI安装与模型/服务验收已完成。Windows未做宿主/VM运行，未发布macOS/arm64，未移动旧标签。
