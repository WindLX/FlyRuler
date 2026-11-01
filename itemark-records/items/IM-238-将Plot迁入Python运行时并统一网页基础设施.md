---
id: IM-238
kind: work
group: plot
title: 将Plot迁入Python运行时并统一网页基础设施
status: done
depends_on:
- IM-233
- IM-232
completion_note: 第五轮对数横轴截断问题已修复：依据原始有限正值样本计算域，统一显示/取数/联动，支持显式正值范围和配置往返；无正值或非法边界明确提示。Python、前端、实际浏览器、相关根级门禁及重建产物窄验收通过。远程候选验收仍归IM-237。
completion_evidence: results/plot-runtime-migration/log-axis-{python,frontend,browser-target,api,gates,build,distributions,wheel}.log；packages/fly_ruler/plot/test-results/plot-log-axis.png；tests/axes.test.ts、tests/chart-panel.test.ts、tests/browser/plot.spec.ts和tests/std/runtime/plot/test_plot.py
---

## 目标

实施[[IM-233]]与docs/adr/0001-plot-python-runtime.md：Plot迁入std runtime，提取Graph共用_web，删除Plot Deno/CLI/TS/Matplotlib导出并同步测试、文档与CI/CD。

## 验收

完成设计记录中的后续实施验收；Graph公共入口与已有行为不退化。运行窄回归、前后端检查、实际浏览器、wheel/sdist资源验收及适用根级门禁，准确记录平台与远程CI限制。

## 当前下一步

第五轮对数轴修复与本地验收完成，无剩余本轮修复项。远程候选验收继续由IM-237承接，等待用户授权提交/推送；本轮未触发远程工作流、提交或发布。

## 进展

- 2026-11-01：Python View/Panel/Presentation、Record原始列便捷读取与共享_web已实现；前端移除目录/变量选择与TS编辑，支持面板/曲线组织、颜色/轴/联动和Python呈现导出，百万点二进制取数与原始样本查询已接通。Graph回归、Plot Python窄测试及真实浏览器均通过。正在完成发行资源、全量测试和文档门禁，尚不将实现标为完成。
百万点概览实测：原始XY 16000000字节，width=1000时响应37152字节/2322点，约0.0134秒；保留峰值1000与NaN断点。已验证点击图内坐标查询完整原始样本，而非读取概览采样点；浏览器覆盖横轴联动缩放请求、曲线移动、样式导出与标签页隔离。最终wheel/sdist构建成功；隔离环境Graph/Plot网页与二进制API启动通过，完整后端/原生产物验收也已通过。
最终失败项复验为2 passed；公开API目录和Record测试列头均已纠正。浏览器测试服务显式使用--no-open-browser，避免回归启动系统默认浏览器；真实浏览器重测通过。旧Plot设计事项IM-54已归档保留历史，当前实施状态唯一归本事项。
- 2026-11-01：IM-239只读复核发现收尾遗漏，收回先前“无剩余本轮实现项”的判断：根/包justfile帮助仍宣称Plot需要Deno或不进入wheel；RELEASING和安装/API首页仍含已删除Deno/TS协议说明；version.py保留已无目标的--no-docs；plot.py示例未演示Record取数、Presentation复用及其docstring声称的阶梯线。核心迁移及既有本地验证仍有效，以下仅重新打开收尾范围。
- 2026-11-01：开始处理IM-239的三类收尾：清理just/安装/发布/API首页旧描述并删除无效--no-docs；保留现有数组绘图示例，新增Record→Parquet/Loader→呈现代码导出与重载的真实教学路径及进程回归。远程Actions不触发。
- 2026-11-01：收尾实现已补齐：清理根/包justfile、安装/发布说明和API/开发文档的旧工具链描述；删除--no-docs及其参数分支并新增拒绝回归；数组示例实际展示阶梯线/标记，新增plot_record.py完整演示Record两batch→Parquet→无模型Loader→Presentation代码导出/重新加载→真实HTTP校验，目录、文档片段和进程测试同步。示例发现连续状态输出取更新后高度，已将记录时间明确为步末时间。
- 2026-11-01：完成两项P2修复：ChartPanel的series.name、legend.selected与图例事件按稳定曲线id关联，legend/tooltip只显示label；横轴导航域取数据、显式配置与联动窗口并集，配置范围可扩展到数据域外，百分比缩放使用相同轴域。新增3项组件回归，test:unit改为tests/*.test.ts确保本地/CI包含新文件；真实浏览器新增重名独立显隐、渲染轴坐标探测、Python导出→重载→apply→浏览器恢复检查。
- 2026-11-01：第三轮两项状态修复完成：手动横轴上下界通过setXLimit统一替换viewport并传播到x_link组，清空双界恢复自动范围；原始样本携带curve身份，选择变化同步清空并使旧请求失效，只有当前选择的最新请求可写入读数/错误。新增4项样本身份/切换/逆序响应/旧错误回归和1项范围覆盖/联动/清空回归；真实浏览器增加缩放→手动范围、完整读数→切换、阻塞旧响应→切换→恢复响应路径，截图检查联动轴域。用户手册同步说明操作语义。
- 2026-11-01：第四轮面板生命周期修复已实现：Panel.line在任何数组/样式/数据注册前检查所属面板存在，失效句柄抛Unknown panel且View不变；merge删除源面板对应ranges，重用panel-1时不继承旧viewport。新增Python apply后失效句柄原子失败/存活句柄继续使用回归，扩展前端单测并新增真实拆分→缩放→合并→重建浏览器路径及实际轴坐标验证。用户手册与生成API同步。Plot Python7项、前端10项、浏览器4项通过；wheel/sdist重建且库存/当前代码与网页验收通过，隔离wheel服务/失效句柄行为通过。根级门禁仍在运行。
- 2026-11-01：第五轮对数轴修复：服务快照一次计算positive_xmin/positive_xmax（x>0且x/y有限）；前端axes.ts统一线性/对数域、显式范围与联动窗口，图表、取数和范围编辑共用。对数轴不传非正边界，非正样本断开显示；无正值视图或非法显式边界显示双语提示，Python PanelConfig拒绝非正的显式对数横轴边界。补充元数据/配置Python回归、5项域计算和2项提示组件回归，并用真实浏览器核对含零/负值数据的端点、混合刻度联动缩放、手动正值范围与导出/加载/apply后的实际轴域。文档与生成API同步。

## 历史进展

## 计划

1. Python视图/呈现/Record/二进制数据与共享网页层。2. 保留ECharts的精简交互前端与浏览器回归。3. 删除旧后端与发行依赖，更新打包、版本脚本、CI/CD、文档和示例。4. 窄测试后执行项目门禁与实际产物验收。

## 实现结果

Python runtime.plot公开View/Panel/CurveStyle/PanelConfig/Presentation及serve/start，完整数据快照保留在Python，浏览器按曲线/窗口/像素宽度读取小端float64 XY，支持原始样本查询与Python呈现配置导出。Record便捷入口复用Recorder列布局，Loader新增无模型完整列读取，原模型辅助行为保留。Graph/Plot共用runtime._web和prepare_web资源准备器；保留Graph公共入口，删除Plot Deno/CLI/TS/Monaco/DuckDB/旧工作区/文件监听/Matplotlib导出与独立发行链，更新CI、版本来源、文档、示例目录和AGENTS规则。

## 验证结果

四项根级静态门禁check-packages/check-models/check-toolkit/check-docs通过；Rust单测231通过。Python全量初跑1808 passed/51 skipped/2 failed，失败为新API示例目录漏登记、早期Record测试使用错误列头；均已修复，最终--last-failed两项通过，新增负例与Plot/Graph窄回归均通过，未重跑已有效的全量部分。教学示例62 passed/3 skipped；文档工具23单测、图示和28个引用示例通过；Graph/Plot真实浏览器通过，涵盖原始样本点击、联动缩放数据请求、曲线移动、样式Python导出和标签页隔离。最终wheel/sdist已构建并检查当前网页；隔离安装Graph/Plot静态资源与二进制XY基本验收通过，完整数值/原生/搬迁/C++验收沿用同一未变更数值实现的隔离结果。
2026-11-01收尾复验：check-packages/check-toolkit/check-docs通过；test-docs通过（23项工具单测、图示、29个真实引用脚本）；check-ci/test-ci通过（11项CI回归）；Plot真实浏览器通过并检查实际截图，阶梯线和标记显示正常。test-examples初跑63 passed/3 skipped/1 failed，失败进程收集的断言仍为5.0m；依据连续输出更新时序改为步末时间和5.1m后，相关3项窄回归通过，最终--last-failed单项通过，未重复已通过的63项。3项显式native/C++/PX4环境目标仍未启用。版本参数拒绝和示例目录契约回归见audit-fixes-contracts.log。
第二次审查：32项Plot Python/网页资源/发行契约/示例目录窄测试通过，但这些测试不覆盖同标签图例和数据域外横轴范围；ECharts实际引擎复现两项缺陷，IM-238退回todo，不再宣称无剩余本轮修复项。
两项P2最终复验：Plot check/test通过（2个单测文件、5项测试）；真实Python后端浏览器2项通过，复用原始样本/缩放/移动/导出/标签页隔离回归并新增重名图例与[-5,25]轴域往返。截图在全部曲线响应和绘制完成后检查。根check-toolkit/check-ci/test-ci通过（11项CI回归）。wheel/sdist重新构建成功，发行库存验收通过且逐文件确认两份产物均包含当前Plot网页。数值核心未改，未重跑既有全量数值验收。
第三次真实浏览器审查复现两项状态衔接缺陷：缩放后手动[-5,25]未覆盖旧viewport；baseline.h原始读数在切换candidate.h后被错误标识。退回todo承接修复；此前其他本地验证仍有效，未重复全量测试。
第三轮修复最终验证：Plot check/test通过，3个单测文件共10项通过；真实Python后端浏览器3项通过（包含前两轮图例/范围/导出重载回归）。check-toolkit/check-ci/test-ci通过，CI单测11项；check-docs含API漂移通过。wheel/sdist重新构建并通过库存及当前网页资源一致性验收。数值核心未修改，沿用此前数值和隔离安装证据，未重跑全量数值/跨平台构建。
第四轮审查实际复现两项面板生命周期缺陷：失效Panel.line静默创建无归属曲线；同名重建面板继承已删除面板的缩放。退回todo承接修复，既有数值/前轮验证仍有效。
第四轮最终：Plot Python7项、前端10项、浏览器4项全部通过；check-packages/check-toolkit/check-docs/check-ci/test-ci通过（CI11项），API由生成器更新且漂移通过。wheel/sdist重建成功，库存及当前model.py/网页逐文件核对通过；既有隔离wheel环境更新到本轮产物后，失效句柄原子拒绝、包内网页和API通过。前轮数值/Graph证据沿用，不重跑未变化的全量数值与跨平台构建。
第五轮坐标边界审查：实际浏览器与ECharts引擎复现横轴log截断正值范围；示例[0,20]实际仅显示[1,10]。退回todo承接该P2，前四轮测试证据仍有效。空/单点/常量/全断点数据检查无新增发现，未重跑未受影响的全量测试。
第五轮最终：Plot Python8项、前端17项通过；原有浏览器4项通过，新增对数浏览器回归最终按完整断言脚本单独运行1项通过。早期扩展新浏览器脚本时出现1项等待超时，误并行验证另出现端口占用；已停止并行，最终单独回归通过，日志保留browser-initial和browser-target，不把失败计为成功。check-packages/check-toolkit/check-docs/check-ci/test-ci全部通过，CI11项；生成API和漂移通过。wheel/sdist重建及当前Python/网页库存核对通过，隔离wheel正值元数据、显式边界校验和网页启动通过；数值核心未变，沿用既有全量数值证据。

## 证据

docs/guide/components/plot.md; docs/dev/components/plot.md; docs/api/std/runtime/plot/index.md; packages/fly_ruler/examples/std/plot.py; packages/fly_ruler/tests/std/runtime/plot/test_plot.py; packages/fly_ruler/plot/tests/browser/plot.spec.ts; results/plot-runtime-migration/保存测试日志、安装证据、百万点测量与实际界面截图；dist/fly_ruler-0.1.5.tar.gz及dist/fly_ruler-0.1.5-cp39-abi3-linux_x86_64.whl为本机构建候选。
收尾日志：results/plot-runtime-migration/audit-fixes-{packages,toolkit,docs,docs-final,ci,browser,narrow,contracts,examples-initial,examples-recheck}.log；浏览器截图packages/fly_ruler/plot/test-results/plot-runtime.png；新增教学源packages/fly_ruler/examples/std/plot_record.py。

## 验证边界

本机Linux验收；全量51项按既有环境条件跳过（CUDA不可用，以及已安装后端时不适用的缺失代理测试），示例native/C++/PX4显式环境目标3项未启用。未运行Windows/macOS宿主构建或远程GitHub Actions；CI/CD配置及本地范围/发行资源回归已更新并通过。未提交、推送、打tag或发布，版本号未修改。
