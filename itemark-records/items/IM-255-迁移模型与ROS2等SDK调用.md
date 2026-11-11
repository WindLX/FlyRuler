---
id: IM-255
kind: work
group: workspace
title: 迁移模型与ROS2等SDK调用
status: done
completion_note: 四模型与实际ROS2消费者完成破坏式迁移，CLI保留已存Casadi目标图；PX4/proto/stick/viz无旧核心真实消费者，不制造改动。
completion_evidence: quad53、F1627、eVTOL2；GTM独立临时环境system/trim35+reference/engine35+四后端16；四模型严格类型通过。ROS2工程14、基础wheel1、最新候选wheel无provider独立CLI/CMake1通过（4.40s，[2.25,4]）；设备/ROS/Docker/PX4 SITL不在本轮执行，正式最低PyPI版本待发布前确定。
parent: IM-246
depends_on:
- IM-252
- IM-253
---

## 目标

迁移四个飞行器模型及ROS2/PX4等SDK实际使用的编译、保存、恢复和工程导出入口。

正式设计：docs/dev/components/core/16-model-artifact-export-design.md。

## 验收

- [x] quad/GTM/F16/eVTOL编译运行示例和已有数值回归适用项通过，物理与DSL不变。
- [x] ROS2 Python/CLI在真实core artifact路径上生成native工程，不再接收Compiler或私有缓存目录。
- [x] PX4/proto/stick/viz按真实引用盘点迁移；未使用旧入口者记录无需改动，不制造新依赖。
- [x] 独立子仓/环境各自验证；硬件、Godot、跨平台未执行条件如实记录，不伪称通过。
- [x] 原有用户改动保留，不提交/推送，不实现用户尚在学习的ROS节点与生命周期。

## 阶段接口与责任

generate_project(model,...)不再接受Compiler；CLI由reader.read_program→projects.export，保留用户手写节点业务。

责任：该阶段实现者负责本项代码、直接调用者和窄检查；最终集成者负责跨阶段核对。已获用户实施授权；生产、消费者与验证由本轮指定owner分别负责。

## 下游迁移范围

models/fr_quad、fr_gtm独立仓、fr_f16、fr_evtol；packages/fly_ruler_ros2、PX4/proto/stick、viz的实际引用。

## 当前下一步

本轮迁移验收完成；以后发行前用既有版本工具设定正式最低依赖版本，用户手写节点与设备任务仍按原事项进行。

## 进展

已建立范围、依赖和验收契约，未开始实现。
- 2026-11-11：四模型首轮源码/示例/测试迁移完成，native直接消费ModelProgram，轨迹验证共享一次prepare。GTM临时独立环境/tmp/flyruler-im255-gtm已安装本地候选core并构建；未改日常环境、锁文件或版本。候选API未发布，未来正式发行需调整依赖最低版本；当前等待实际行为与类型验收。
- 2026-11-11：模型窄/项目验收：quad全53通过（31s，含CasADi/JAX/native一致性），eVTOL2通过，F16系统14及backend窄选7通过。ROS2默认无ROS工程14通过/7.94s（artifact CLI到真实CMake/数值/完整部署描述），基础wheel隔离1通过/1.04s；候选export隔离待共享core wheel。GTM trim本地命名冲突已修，剩目标身份问题交核心owner。
- 2026-11-11：ROS2 CLI最后消费缺口已修：Casadi target-program保留已存图，其他输入恢复ModelProgram；不读私有cache目录。最新core候选wheel+ROS2 wheel隔离安装后，删除唯一producer/provider脚本，独立CLI export并真实CMake得到[x_next,y]=[2.25,4]，1 passed/4.40s；窄mypy/Ruff/格式通过，子仓及root说明已同步。
