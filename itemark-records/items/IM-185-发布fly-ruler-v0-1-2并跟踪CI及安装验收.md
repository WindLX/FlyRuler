---
id: IM-185
kind: work
group: workspace
title: 发布fly-ruler v0.1.2并跟踪CI及安装验收
status: done
completion_note: 完成v0.1.2标签推送及Linux/Windows x86_64手动发行：PyPI三个文件公开，GitHub七个资产正式发布于现有私有仓库，需账号授权下载。已按IM-190移除两个安装脚本附件。ROS2/Studio不发行。
completion_evidence: https://pypi.org/project/fly-ruler/0.1.2/；https://github.com/WindLX/FlyRuler/releases/tag/v0.1.2；build/publish-v012/pypi-evidence.json；github-assets.json；wheel-evidence/evidence.json；windows-validation.log；windows-plot-validation.log；published-smoke.log。
---

## 目标

推送已验收main与更新后的v0.1.2，跟踪普通CI、正式发行与发布后安装。发行仅限core/std Python包及Graph/Plot，ROS2/Studio不打包发布。

## 验收

远端main与v0.1.2对齐授权发行提交；CI失败及手动发行结果可核查；PyPI公开包、GitHub私有发行资产范围和授权下载入口已核对；失败或未测范围准确交付。

## 当前下一步

本次发行完成，源码保持v0.1.2/38f41a9。新增实验工作区快照不推送、不加入发行标签。Windows native/C++工具链构建未在本轮运行，后续须在原生Windows CMake/MSVC环境验收；本轮Windows值/记录与工具均为Docker/Wine运行检查。macOS和Linux ARM64未提供本轮预编译资产，发行说明已明确。

## 进展

沿用IM-184本地门禁与产物验收；本轮不重复全量回归、不提交实验组件或其他工作区修改。已核对发行配置显式排除Studio，wheel/sdist拒收ROS2/Studio，工具矩阵仅Graph/Plot。
main已成功推送38f41a9eeac976efeb0732974ac90ed11f0f32c0；所需proto/stick gitlink提交均可在各远端查询。远端v0.1.2原不存在，GitHub Release与PyPI 0.1.2均尚不存在；没有执行强推或上传。
普通CI https://github.com/WindLX/FlyRuler/actions/runs/38699168308 在runner分配前失败（0 steps，runner_name为空）。check-run 116302897063注解：The job was not started because recent account payments have failed or your spending limit needs to be increased. Please check the Billing & plans section in your settings。此为账户计费阻塞，不是代码测试失败；不重试相同受阻作业、不绕过发布门禁。
发行候选保持38f41a9，沿用IM-184本地全部门禁；ROS2/Studio不在发行构建范围。本轮记录保存在本地，不为更新事项状态改变发行提交。
本轮已推送v0.1.2（远端此前不存在）。本机有Docker及manylinux_2_28_x86_64镜像，可准备正式Linux候选；旧dist/内产物早于本次提交，不复用为新发行。常用PyPI发布环境变量均未设置，不读取或展示密钥。
用户改为手动发布Linux与Windows，不使用本地Actions，不发行macOS。已从38f41a9干净导出构建manylinux_2_28_x86_64 wheel/sdist，以及MSVC win_amd64交叉wheel和Windows Graph/Plot；正式Linux隔离验收全通过（NumPy/CasADi/JAX轨迹、native/batch/C++/迁移加载及GLIBC<=2.28）。正在准备Windows运行验证，不将交叉编译成功等同运行通过。
PyPI手动上传通过标准twine读取既有发布配置完成，未读取或输出凭据。公开版本已确认两个文件：manylinux_2_28_x86_64 wheel与sdist；Windows暂不上传。Windows运行验证已解决Wine8缺少bcryptprimitives及Wine10 UCRT缺少crealf的环境问题，下一步改为可写/release工作目录重新运行验收（默认Z盘根目录不可写）。
PyPI最终为manylinux_2_28_x86_64 wheel、win_amd64 wheel、sdist共三个文件。Windows候选通过Windows CPython3.12+Wine10的NumPy/CasADi/JAX十步轨迹、Recorder→Loader、矩阵顺序和线性系统检查；Graph/Plot均通过HTTP页面、实际artifact/Parquet API检查。Plot跨目标自动node_modules布局未保存CommonJS依赖别名，改为从冻结依赖物化平铺node_modules并以--node-modules-dir=manual --include node_modules/编译；在只有二进制和LICENSE的staging目录运行通过，未修改tag源码。Windows native/C++构建明确未运行。
GitHub草稿多文件上传通过本机代理出现HTTP408，已保留成功文件并通过gh标准授权改为上传域名直连（仅本次进程NO_PROXY=uploads.github.com，GODEBUG=http2client=0），最终9个资产的名称、状态uploaded与本地大小全部匹配。2026-10-15北京时间16:10正式发布，isDraft=false、isPrerelease=false。公开包已从PyPI在新venv安装0.1.2并运行十步及Recorder→Loader检查通过。没有读取或输出发布密钥。
最终确认GitHub仓库可见性为PRIVATE，匿名资产URL返回404。GitHub isDraft=false表示正式Release而非公开仓库；发行说明已补充授权账号使用gh release download的方式，并通过实际授权下载安装脚本验证。未改变仓库可见性。标准安装脚本的匿名下载路径不适用于该私有仓库；PyPI公开安装不受影响。
后续按用户要求从v0.1.2删除install-graph.sh与install-plot.sh两个附件，发行说明同步调整；现有七个Python及Graph/Plot包不变。后续打包、上传范围与回归见IM-190。
