---
id: IM-160
kind: work
group: workspace
title: 合并Graph与Plot为FlyRulerStudio
status: done
completion_note: 已保存实验性 Studio 工作台代码、独立构建和验证入口；按用户要求撤回根 README、CI 和正式文档的 Studio 入口迁移，Graph/Plot 仍独立。
completion_evidence: packages/fly_ruler/studio；packages/fly_ruler/tests/tools/test_installers.py；本轮 Studio just pre-commit 完整通过：56 项前端、33 项 Deno、1 项 Python、4 项二进制、3 项浏览器回归。
dropped: true
---

## 目标

实施用户确认的浏览器Studio：多资源选择、Dockview文档分屏、GridStack绘图预设与缩放、独立多脚本、仿真数据到模型追溯、工作区保存和统一命令。

## 验收

多目录同名数据隔离；多文档状态独立；真实拖拽缩放与九宫格；精确单向追溯；脚本失败与覆盖确认；快照导入和Python原始数据导出；统一二进制及适用toolkit/docs门禁。

## 当前下一步

保留实验性 Studio 代码；完成度不足，暂不接管根 README、CI、正式文档与 Graph/Plot 入口。

## 进展

- 2026-10-12：统一目录、共享类型和三路实施分工已建立。Deno默认发布时间策略拒绝Dockview8.5.1，改选已发布稳定8.4.1；GridStack14官方Vue包可用。此前根用户变更保持。架构报告保存在临时目录，不作为工作状态文档。
- 2026-10-12：独立旧版服务的真实鼠标验证：横向缩放可752→376px；垂直拖350px高度880→882px失败。仅在临时浏览器响应固定rowHeight后436→772px通过，确认自适应行高随图表h反向变化抵消垂直缩放。Studio使用GridStack固定网格单位并将加入真实pointer回归。
- 2026-10-12：根级check-packages、check-models与CI check/test均通过；首次Studio Vite打包暴露VueFlow core1.42.1/minimap1.5.4缺isMacOs导出，已对齐现有Graph的core1.48.2。源码Deno配置改manual node_modules，运行打包配置auto仅用于干净staging，避免改写pnpm解析结果。后续仍需Studio浏览器/构建/二进制与toolkit/docs门禁。
- 2026-10-11：统一工作台真实浏览器已通过纵向resize、九宫格、Dockview分屏/刷新恢复和变量到精确模型端口跳转。多脚本独立输出已跑通；关闭后草稿未丢弃暴露同目录全部文件误归属，正在修正。版本与CI静态/9项测试通过。
- 2026-10-12：最终实现：一套Studio前后端，Dockview文档停靠、GridStack预设和真实缩放；多根发现、校验快照与单向精确追溯；独立脚本页和显式保存；工作区/旧快照导入/资源重新定位/Matplotlib全量导出。验收：55项Vue、33项Deno、1项Python导出、31项安装器、4项独立二进制与3条真实浏览器流程通过；toolkit/docs/版本/CI门禁通过，文档19项单测与20个教学示例通过。浏览器补充确认模型端口可读尺寸、保存视口精确恢复、GUI导出可点击及删除数据重新定位。
- 2026-10-12：交付追加：绘图页的数据源选择指令带文档身份，面板重新挂载不会被其它图页最后选中的数据源覆盖；新增隔离回归通过，前端总计56项。最终重新构建后的三个二进制哈希一致，真实浏览器3条与独立二进制4项再次通过。
2026-10-12：用户要求本轮提交 Studio 代码，但撤回根 README、CI 与正式文档中的入口迁移；已备份并撤回这些迁移。ROS2 不纳入本次提交。
- 2026-11-01：废弃（用户决定退役Studio；实现及分支删除，保留本记录作为历史，不再表示当前架构。Graph迁入std见IM-232。）

## 历史进展
