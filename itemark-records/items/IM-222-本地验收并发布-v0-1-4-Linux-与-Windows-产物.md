---
id: IM-222
kind: work
group: workspace
title: 本地验收并发布 v0.1.4 Linux 与 Windows 产物
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

按用户授权发布 fly-ruler v0.1.4：完整本地 pre-commit，构建并验收 Linux x86_64 与 Windows x86_64 的 Python wheel、sdist 和 Graph/Plot 工具；提交、打 tag、上传 PyPI 与 GitHub Release。GitHub Actions 额度不足，本轮以本地门禁替代远程 CI；不包含 ROS2、Studio、两个安装脚本和 fr_flexop，不使用 subagent。

## 验收

1. 完整根 pre-commit 与版本一致性通过；修复实际失败并补跑受影响项。
2. manylinux_2_28 x86_64 和 Windows MSVC x86_64 的最终 wheel 隔离验收，sdist 清单正确；Graph/Plot 两平台工具包只含程序和许可证，排除安装脚本。
3. 提交所有范围内更改，保留 fr_flexop；v0.1.4 标签对应发行源码，不重指已公开标签。
4. 使用本机已配置凭据上传 PyPI，创建 GitHub Release；核对资产和公开索引版本，完成干净安装与最小实际运行。

## 当前下一步

完整pre-commit和最终Linux/Windows产物验收均通过；提交发行准备、更改与IM记录，推送main和精确v0.1.4标签，以本机凭据上传PyPI并创建GitHub Release，完成公开索引安装核对后关闭本单。

## 进展

- 2026-10-16：用户授权正式发布，并明确 GitHub 额度不足、以本地校验为准；确认本机已配置 PyPI 凭据，可直接尝试上传。远程当前无 v0.1.4 tag/Release，PyPI 0.1.4 返回404。
- 2026-10-16：Linux manylinux_2_28 wheel与sdist已从72b99de冻结源码构建，verify_sdist、CPython3.12+uv隔离wheel验收、verify_manylinux均通过，最高GLIBC2.28且动态依赖齐全。Graph/Plot Linux构建与Windows Deno交叉编译已完成，Linux Plot二进制2项运行回归通过。Windows VM内最终MSVC wheel已构建，正在全新环境验收；不为提速重建已经完成的wheel。全部候选集中在packages/fly_ruler/build/release-v014/dist，待完整pre-commit与Windows实际产物验收通过后统一上传。
- 2026-10-16：Linux/Windows共4个Graph/Plot最终归档已检查，均仅含程序与LICENSE，无安装脚本。Linux解包运行以及Windows VM实际执行交叉编译.exe均通过版本、HTTP健康、前端资源与真实artifact/Parquet目录读取；Windows未装外部Deno时Plot仍可查看数据（脚本执行仍需外部Deno，沿用既有契约）。Windows MSVC最终wheel已生成，正在隔离NumPy/CasADi/JAX/native验收，并追加两模式scalar/batch包含observe的新进程搬迁验证。pre-commit完整核心测试仍在执行，无已报告失败。
- 2026-10-16：首轮完整pre-commit的Python段结果为1681通过、51显式跳过、3失败：两个Block策略边界断言仍按两阶段计数，flow持久化断言仍按四入口计数。已按新增纯观测的三阶段/五入口更新回归，并增加恢复observe数值检查，相关42项通过；生产实现未改。Windows完整wheel验收发现VM未启用LongPathsEnabled，290字符复制探针copy2/copyfile均失败；启用标准Windows长路径设置后同一探针两者通过。已把该设置补入MSVC环境安装脚本、用户依赖说明及回归（4项通过）。两平台wheel源码与此前冻结候选相同，无需重建；完整根pre-commit已重新启动，Windows同一wheel全新隔离目录复验中。
- 2026-10-16：Windows完整验收进一步区分出两个边界：LongPathsEnabled解决文件复制，但LoadLibraryEx仍拒绝长DLL名；native loader现只在Windows构造扩展绝对路径（含UNC），三项路径回归通过，两平台wheel/sdist已重建。随后发现通用验收器试图在进程内删除已加载的源DLL（Windows拒绝）；已改为独立持久缓存的producer子进程先退出，再真正删除其缓存并在新进程数值对拍，沿用IM-218既有生命周期方法，不忽略删除错误。正在用修正后的同一最终wheel复验，尚未打tag或上传。
- 2026-10-16：最终Windows wheel隔离验收通过（CPython3.12/uv、NumPy/CasADi/JAX、native、batch、C++、新进程搬迁且源缓存真实删除）；最终Linux同类验收、sdist和manylinux检查通过。Windows交叉工具实际启动与数据读取通过。两wheel各159个Python/类型/模板文件逐字节与当前源码一致（未用额外哈希）。Windows off模式的退出临时DLL清理告警属于非致命已知限制，另建core待办并写入发行说明，默认持久缓存不受影响。完整pre-commit包与四模型测试通过，剩余工具/文档门禁仍运行。
- 2026-10-16：完整第二轮根just pre-commit已以exit0结束：231项Rust；core/std/release 1685通过、51显式跳过、2subtests；教学示例、RL、四模型、Graph/Plot服务/浏览器、安装器fixture、文档工具/图示与27教学脚本、API漂移及9项CI源码测试全部通过。新增DLL路径3项、bundle producer子进程1项单独通过，更新后的core strict mypy及release lint/format通过。最终候选共7件：2个x86_64 wheel、1个sdist、4个Graph/Plot工具包，逐项清单确认排除ROS2/Studio/FLEXOP/两安装脚本。Linux最高GLIBC2.28，Windows完整隔离与两模式四组合专项通过。Windowsoff退出清理告警记录为IM-224，非致命且写入发行说明。准备提交冻结候选；[skip ci]与v0.1.4 tag过滤确保不触发Actions。
