---
id: IM-202
kind: work
group: workspace
title: 推送v0.1.3并准备Linux与Windows正式产物
status: done
completion_note: main与现有v0.1.3已推送；Linux/Windows七个正式候选与发行说明准备完成，最终产物验收通过。自动CI受GitHub计费阻塞，未手动发布。
completion_evidence: 远端main与v0.1.3指向1e0c7da；build/publish-v013/release-inventory.json、wheel-evidence-final/evidence.json、glibc-final/evidence.json、verify-sdist-final.json、windows-validation-neutral.log、linux-x86_64-tools-evidence.json、windows-x86_64-tools-evidence.json、twine-check.log；Actions runs 38746927426与38747371493。
---

## 目标

推送已验收 main 与现有 v0.1.3（1e0c7da），沿用 v0.1.2 的 Linux x86_64 与 Windows x86_64 路线准备正式候选及验收证据；macOS/Linux ARM64 不在本轮预编译范围，不发行 ROS2/Studio/两个安装脚本，不改动 FLEXOP。当前阶段为准备，不手动上传 PyPI 或创建正式 Release。

## 验收

远端 main/tag 对齐；精确提交干净导出；manylinux_2_28 wheel/sdist 与 Windows MSVC wheel、Graph/Plot 双平台四个工具包完整；跨后端/保存加载/工具实际数据路径运行检查及发行清单通过，明确 Wine 与原生 Windows 验证边界。

## 当前下一步

候选已由IM-203消费并正式上传PyPI/GitHub；公开索引安装及回下载工具验收通过。发行完成，工具访问仍需私有仓库权限。Windows原生native/C++工具链未验证，Wine运行范围见IM-203。

## 进展

main 已推送 1e0c7da。普通 CI run 38746927426 在分配 runner 前失败（0 steps）；check-run 116462898867 注解为账户支付失败或 spending limit 不足，需用户处理 GitHub Billing & plans 才能恢复托管 CI。不重试相同受阻作业；既有发布工作流依赖成功分支 CI，不能据此开始五平台构建。
main 与 v0.1.3 已成功推送并对齐 1e0c7da。tag CI run 38747371493 同样计费受阻；发布不进入平台构建或上传，未运行 macOS。已从 tag 干净导出，Linux manylinux_2_28 与 MSVC win_amd64 初版 wheel/sdist及四个新工具二进制构建成功。Linux release profile 全项验收、GLIBC<=2.28 与 sdist 检查通过；正式收尾改用声明要求的 Maturin1.15.0 重新封装候选，Windows/Wine 与 AlmaLinux8运行验收继续。
最终候选由 Maturin1.15.0 / Rust1.97.1 生成。Windows SBOM 的构建机个人路径已通过中性路径重新打包消除；Linux Plot 自动 node_modules 打包在隔离容器缺少 DuckDB CommonJS 绑定，改为物化同一锁定依赖的 manual node_modules 后重新打包，AlmaLinux8 中实际查询通过。产品源码及公开 tag 未改变。
最终 Linux release profile、GLIBC2.28、sdist 检查通过（wheel-evidence-final/evidence.json、glibc-final/evidence.json、verify-sdist-final.json）；AlmaLinux8 三后端十步及记录回读通过（alma8-release-validation.log）。Windows 最终 wheel 在 Docker/Wine 重新完成 NumPy/CasADi/JAX 十步与记录回读（windows-validation-neutral.log），原生 Windows native/C++ CMake/MSVC 未运行。Graph/Plot 双平台实际模型、HTML服务和十行Parquet查询通过（linux-x86_64-tools-evidence.json、windows-x86_64-tools-evidence.json）。证据均在 build/publish-v013/。
release-inventory.json 检查七个最终附件：两wheel、一sdist、四工具包；工具包只有可执行文件和LICENSE，无ROS2/Studio/FLEXOP/两个安装脚本。发行说明候选在 build/publish-v013/release-notes.md。未手动上传PyPI或创建GitHub Release。

## 历史进展
