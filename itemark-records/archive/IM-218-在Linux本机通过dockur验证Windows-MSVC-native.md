---
id: IM-218
kind: work
group: core
title: 在Linux本机通过dockur验证Windows MSVC native
status: done
completion_note: 已在本机dockur/KVM Windows11 x64实际构建并安装源码wheel，最终冻结0.1.4候选四组MSVC native及两种SS/LPV资源验收通过。修复NOMINMAX冲突和Windows长路径构建，改正验收DLL生命周期、同版本wheel重装，并支持离线安装器和新候选目录；用户/开发文档及证据已同步，VM已正常ACPI停机且保留。
completion_evidence: 仓库外 $HOME/flyruler-windows-native/run-20261016/summary.json、source-014-final.zip、validation-014-final、exchange/native-014-observe/report.json、exchange/state-014/report.json 和逐case configure/build/恢复日志；C/CXX均MSVC19.44.35229.0，两种batch启用OpenMP。相关Linux/core/release77项+2subtests通过，observe扩展后9项复验通过；四组根静态检查与最终check-docs/API漂移通过，27个文档示例通过。实现与回归在packages/fly_ruler/tests/release/{prepare_msvc_vm.py,test_msvc_vm.py,windows_msvc/}及codegen/casadi/{builder.py,native.py,templates/native_resources/native_resources.cpp}；用户/开发native章节已更新。
---

## 目标

在本机Linux Docker/KVM运行持久化Windows 11 VM，复用现有Windows/MSVC脚本从当前源码构建wheel并实际验收native，修复问题，保留日志与报告；同步用户/开发文档的跨平台依赖和开发侧dockur流程。不使用subagent，不触碰飞机受限数据，不提交或推送未经本次授权的变更。

## 验收

1. Windows VM实际安装并用MSVC x64编译当前源码；独立Windows Python环境，不复用Linux二进制。2. scalar/batch×external_npz/embedded四组真实数值及新进程归档搬迁恢复通过，C/CXX编译器ID均为MSVC；补齐SS/LPV状态输出验证。3. 保留安装、wheel、configure/build、验收日志及版本/源码快照报告；失败保留可恢复环境。4. 用户/开发native章节详细解释Linux、Windows及其他实际支持平台的编译/运行依赖，开发文档说明VM初始化、执行、复验、停止与恢复。5. 相关脚本回归、类型/格式和文档门禁通过。

## 当前下一步

本项实现与验收已完成，相关修改按本次用户授权纳入专属提交。Windows VM已正常ACPI停机，系统盘、工具链、候选源码与失败/成功证据全部保留；再次使用按开发文档对原compose.yaml执行start，再在客体用新SourceDirectory/WheelDirectory与输出目录复验。

## 进展

2026-10-16：已拉取并固定dockur镜像digest，创建仓库外run-20261016持久化目录，按4核/8GiB/96GiB启动VM；KVM实际工作，Windows 11 25H2官方ISO下载和OEM注入完成，已进入Windows安装。Btrfs storage在创建磁盘前设NOCOW，data.img等实际继承C标记。新增prepare_msvc_vm.py导出独立源码快照、OEM入口和loopback-only Compose，复用install/build/entrypoint/acceptance脚本；两项准备器回归通过。用户/开发文档已补平台依赖和VM流程，正在静态检查。
2026-10-16：Windows安装已写入系统盘并多次正常重启，等待首次启动/OEM工具链阶段。宿主新增的准备器、OEM、SS/LPV验收脚本ruff/format通过；release完整38项和2个subtest通过，根check-packages/check-models/check-toolkit/check-docs均退出0。新增四个状态空间/外部rho(x_out)/x_out的独立Windows验收脚本，CasADi参考手算值已定点验证；真实MSVC结果仍待客体执行，不把宿主Linux预演计作Windows证据。
2026-10-16：客体已完成Windows/MSVC SDK/Python3.12.10/Rust1.97.1安装。首轮OEM在install.ps1下载w64devkit官方GitHub release时连接失败，完整失败报告在外部运行目录exchange/report。宿主从相同官方URL成功取得37.43MB安装器，显式共享给客体；install.ps1增加本地安装器参数及native-tools续跑阶段，不重复安装已就绪的MSVC/Python/Rust。继续实际构建，保留首轮失败。
2026-10-16：native-tools续跑已成功安装GNU objcopy/CMake4.4.4/Ninja1.13.2/maturin1.15.0，当前源码Rust/PyO3 Windows wheel已进入依赖安装阶段。恢复中实测共享目录曾保留旧文件/目录清单，关闭本容器Samba的leases/oplocks并重连Data后刷新，相关操作和恢复边界同步开发文档。临时客体任务入口仅用于本轮诊断与续跑，结束时停止，不新增网络服务。文档运行检查27个正式示例通过，真实Windows报告仍待验收完成。
2026-10-16：当前源码Windows wheel实际构建并安装成功；MSVC19.44.35229.0同时识别为C/CXX编译器。首次native外置标量构建真实失败：native_resources.cpp:55的std::min被windows.h的min宏展开，C2589/C2059。已在包含windows.h前定义NOMINMAX，保留失败候选CMake日志；build.ps1修正为force-reinstall当前wheel，防止同版本续跑仍加载旧包。正在客体内重建/安装并使用新输出目录验收。
2026-10-16：NOMINMAX修复后的Windows external_npz/scalar已实际编译并通过所有数值对拍，随后验收自身在删除已加载.pyd时出现WinError5。已将MSVC验收拆为生产子进程→退出→父进程真正删除原缓存→新进程恢复/缺失资源探针，保留删除成功这一验收条件，不吞异常。新的四组Windows验收正在运行；相关Linux预演同步回归中。
2026-10-16：四组MSVC资源验收已通过，随后SS/LPV的reuse缓存实测触发CMake编译器探测C1041：两层内容键+TryCompile/PDB超过MSVC路径上限。没有缩短示例目录规避，改为Windows builder使用独立短临时source/build工作区，日志仍写正式artifact，构建后复制.pyd再加载；生成CMake输出改为当前source目录。16项builder回归（含长artifact路径分期、日志与清理）通过，Linux资源/native/release合计77项和2个subtest通过。当前SS/LPV两种资源模式已真实MSVC通过，含四Block状态值、x_out/外部rho(x)、第二次缓存命中；正在用修复后的builder重跑四组native。根packages/models/toolkit通过；docs正文检查通过，API core/index与runtime页面漂移已定位，正在按源码重新生成。
2026-10-16：修复后最终四组native-05及SS/LPV state-space-02均通过，已生成summary.json和完整有效源码ZIP，证明所有case采用MSVC短工作区、原cache确实删除。期间共享工作区由其他工作升级到0.1.4并加入observe_fn；已额外冻结candidate-014源码快照，在同一VM从头构建其wheel，不覆盖既有0.1.3证据；当前验收扩充observe入口对拍，等待0.1.4的四组资源及SS/LPV实际结果后收尾。此后以该明确快照为验收对象，不继续追逐无关工作区改动。
2026-10-16：candidate-014的四组资源与两种SS/LPV已通过。扩展observe探针发现冻结快照的BatchModel尚无observe_fn（并行工作稍后已补齐，宿主9项对拍已通过）。采用工作区现成runtime/batch.py完整改动作为唯一补丁补齐该候选，不另改对方设计；保留该探针失败并重装wheel复验4组。build.ps1新增SourceDirectory/WheelDirectory参数，替代本轮临时续跑脚本对固定路径的文本替换，支持文档中的新候选目录流程。
2026-10-16：最终0.1.4候选的四组scalar/batch×external_npz/embedded全部通过，包括continuous/discrete/constrain/observe/flow、参数变化、原cache真实删除后的新进程搬迁恢复及外置资源缺失拒绝；两个batch构建日志含ENABLE_OPENMP。两种资源模式的SS/LPV、x_out、外部rho(x)和真实第二次缓存复用通过。最终summary.json、source-014-final.zip、validation-014-final及各轮失败/成功日志保存在仓库外run-20261016目录。77项Linux/core/release相关回归与2个subtest通过，新增observe后定点9项通过，静态门禁及最终文档/API漂移通过，文档27个示例通过。临时客体任务入口已退出，已请求VM正常停机并保留系统盘。
2026-10-16：最终0.1.4+完整batch observe适配器候选四组验收通过，summary已切换为该最终候选并保留summary-013历史。最终文档静态门禁/API漂移退出0。临时worker已退出，Docker向客体发送ACPI关机并得到Shutdown completed，未强杀或删除系统盘；正常停止的容器ExitCode143已写入报告以免误判。
2026-10-16：用户授权提交本项修改。提交范围限定为Windows短工作区、NOMINMAX、MSVC验收进程生命周期、VM准备/安装/复验脚本、回归及平台依赖文档；共享文件按hunk暂存，不纳入并行IM-211/IM-221的observe或矩阵优化实现。最终Windows报告仍对应已记录的完整冻结候选；observe探针增量留待其API实现一并提交。
- 2026-10-16：IM-222最终wheel全隔离验收扩大了artifact路径深度，发现VM的Windows LongPathsEnabled默认关闭，290字符路径的Python copy2/copyfile均失败；启用该标准系统设置后同一探针均通过。已补齐共用install.ps1安装设置及用户依赖说明，不改变MSVC短临时工作区方案；当前同一0.1.4最终wheel正在更深路径的新隔离环境复验，结果归IM-222。
- 2026-10-16：v0.1.4发行深路径验收已由IM-222完成：共用安装脚本启用LongPathsEnabled，native loader使用Windows扩展绝对路径（含UNC单元覆盖），重建wheel在CPython3.12/uv隔离环境完成NumPy/CasADi/JAX/native/batch/C++与源缓存删除后的新进程恢复；最终scalar/batch×两资源模式四组合亦通过。代码与发行tag为3bcedd2/v0.1.4，VM已正常停机保留。Windows off临时DLL清理告警独立跟踪IM-224，不与长路径问题混同。

## 历史进展
