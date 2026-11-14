---
id: IM-305
kind: work
group: workspace
title: 准备fly-ruler 0.3.0本地Linux和Windows发行
status: done
completion_note: 0.3.0版本、锁文件、发布说明与Actions标签排除已准备；Linux manylinux2.28和Windows x86_64 wheel及sdist已完成最终构建验收。pre-commit按整轮有效结果与修复项/余下分组补跑完成覆盖，不重复22分钟已通过的包慢测。上一阶段已提交58f081a，本轮0.3.0准备修改尚未提交；未打标签、推送或上传。
completion_evidence: dist/v0.3.0/：Linux wheel14622885字节、Windows wheel13933805字节、sdist11468465字节及release-notes.md。最终Linux全发行验收/tmp/fr030-final-linux-acceptance/evidence.json（release profile，CPython3.12+uv，三后端/native/batch/C++/保存搬迁与三网页），GLIBC2.28及动态依赖/tmp/fr030-final-manylinux-abi/evidence.json；Windows归档/tmp/fr030-final-windows-inventory.json及AMD64/Python稳定ABI导入/tmp/fr030-final-windows-pe.log。sdist库存/tmp/fr030-final-sdist-inventory.json、重建/tmp/fr030-final-sdist-rebuild.log和独立安装运行/tmp/fr030-final-sdist-acceptance.log。版本一致/tmp/fr030-versions.log；原完整precommit日志/tmp/fr030-pre-commit-final.log保留2410通过/12失败，修复后12项全通过/tmp/fr030-repaired-tests.log，CMake真实行为/tmp/fr030-cmake-tests.log；current包静态检查和模型53/27/6项/tmp/fr030-remaining-gates.log，包发行50项/示例66通过3个显式环境目标未启用/tmp/fr030-package-remaining.log，最终toolkit实际单测/浏览器/tmp/fr030-toolkit-final.log，完整文档门禁/tmp/fr030-docs-final.log。git diff --check和itemark check通过。Windows未做宿主运行，不使用VM。
---

## 目标

准备fly-ruler 0.3.0的本地手动发行：统一版本、完整pre-commit、Linux x86_64 manylinux2.28和Windows x86_64 wheel及sdist、GitHub手动发行说明。Actions额度不足，不触发远程工作流；本次只准备，不推送标签或上传。

## 验收

版本脚本与锁文件一致；根pre-commit通过；最终资源包含0.3.0文档与Graph/Plot。Linux完成manylinux ABI和独立安装行为验收；Windows交叉构建与归档验收，不使用Windows虚拟机。sdist可重建；记录文件大小、安装结果与真实缺口。ROS2用户修改不动，子仓不顺带升级。

## 当前下一步

用户已授权提交、打v0.3.0标签并手动发布GitHub，后续实际发布状态统一在IM-306跟踪；本准备事项不代表已公开发布。

## 进展

2026-11-14：IM-303已提交58f081a；通过just set-version 0.3.0统一6个版本源并刷新锁文件，使用标准setup-dev同步editable环境。0.3.0标签加入既有Actions排除表，不触发远程作业。Windows通过--features pyo3/generate-import-lib和已有cargo-xwin成功交叉构建；manylinux2.28容器使用Rust1.97.1和Maturin1.15.0成功构建探针，最终资源将在完整门禁构建后重新打包。
2026-11-14：第一轮pre-commit的现有toolchain真实测试失败（508项已通过），为同步0.3.0开发环境和定位故障而中断该轮。最小CMake工程分别验证：显式--toolchain与-D在遗留错误环境值下失败，移除未选中环境默认值后通过。修复_configure_arguments仅对显式toolchain移除进程副本中的环境默认值，不改全局环境；已有CMake真实行为测试随后通过。第二轮完整pre-commit正在执行，不把部分通过记为完成。
2026-11-14：第二轮完整pre-commit中Rust233项通过；包行为2410项通过、12项失败，耗时1300.75秒。逐项发现均为历史阶段/内部名称迁移滞后的验收：积分器拒绝发生在prepare、cubic分析需显式准备资源与资产、CasADi恢复和Windows路径内部hook已私有化、算子不再要求在声明时注册。修正这些行为验收，保留其数值、路径、fresh-process和无依赖恢复要求；prepare补回未知积分方法的可用方法提示。12项全部定向补跑通过/tmp/fr030-repaired-tests.log，复用2410项有效通过证据，不再重跑整套22分钟慢测。
2026-11-14：后续分组执行时发现tests/tools唯一测试只读取pyproject并断言CLI名单仍只有fr-graph；按用户既定规则删除此纯配置文本测试及空测试目录入口，保留Graph/Plot真实浏览器和归档验收。共享模型行为、前端单测/浏览器、文档工具/32个教学源/图示、包发行工具50项和示例66项均完成；3个教学工程真构建开关按既有默认未启用，最终Linux发行验收另有真实native/C++构建。
2026-11-14：最终Linux与Windows wheel和sdist位于dist/v0.3.0；Linux在manylinux2.28容器中构建，最大GLIBC2.28且动态依赖解析通过，最终wheel在CPython3.12+uv独立环境完成NumPy/CasADi/JAX、native与batch、C++工程、保存搬迁、Graph/Plot/Docs实际验收。Windows完成归档、AMD64 PE、python3.dll稳定ABI导入及内置文档0.3.0检查，不声称Windows宿主运行。sdist独立重建并另环境安装验收。
2026-11-14：最终全部分组验收完成，保留原完整命令失败日志和对应修复/补跑结果，不把其改写为一次完整命令退出0。修复后的包行为覆盖为原2410通过加12补跑通过；其余pre-commit分组全部覆盖。最终三归档大小与0.3.0内置文档已核对；Windows最终PE再次检查通过，sdist最终重新构建安装成功。0.3.0的GitHub Release尚不存在，未创建标签或远程Release。发布说明补齐相对0.2.0的声明交付、BuildOptions、effect与native构建接口迁移，而不只记录文档变化。
