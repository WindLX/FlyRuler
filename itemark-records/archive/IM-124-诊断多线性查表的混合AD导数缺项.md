---
id: IM-124
kind: work
group: core
title: 诊断多线性查表的混合AD导数缺项
status: done
completion_note: 已定位为CasADi3.8.1默认多线性插值器的二次求导缺项，FlyRuler资源lowering原样使用该路径。排除GTM专属公式、Jacobian普遍断图和依赖裁切；本记录完成诊断，诊断阶段未实施修复，后续修复见IM-125。
completion_evidence: https://github.com/casadi/casadi/blob/3.8.1/casadi/solvers/linear_interpolant.cpp#L118-L130; packages/fly_ruler/python/fly_ruler_core/codegen/python/templates/resource_init.jinja2; packages/fly_ruler/python/fly_ruler_core/codegen/python/templates/jacobian_functions.jinja2; 本地诊断夹具build/diagnosis-mixed-ad/test_repro.py及probe_gtm.py（忽略产物，非正式回归）
---

## 目标

定位下游舵偏效能对气动状态的混合AD缺项，区分GTM模型、Jacobian算子与CasADi查表实现；本项仅诊断不修复。

## 验收

公开System的双线性解析反例；普通乘法、关闭裁切、原生CasADi和其他后端对照；明确修复归属、数学时序与尚未覆盖的验证。

## 当前下一步

诊断完成；后续修复与验收由 IM-125 管理。

## 进展

- 2026-10-05：公开System二变量多线性表M=alpha*delta复现，效能0.2正确，外层AD=[0,0]，FD=[1.00000000003,0]；纯乘法正确，裁切开关均失败。原生CasADi3.8.1的SX/MX也返回零混合导数，LinearInterpolantJac::get_jacobian源实现把其输出置零。JAX/Torch最小模型混合AD=[1,0]，native效能值及数值FD正确；native不自带外层AD修复。
- 2026-10-05：下游ControllerLoadMap原路径非配平点反馈=[0.04,0,0.03,100,1200,0.06,0.11,0.2,0.01,0.02,-0.01,0,0,2,1,-1,40]，gamma的9项AD全零，中心差分最大绝对项0.0233628733；复现同类问题，不声称复现下游不同测试点的0.1099。
- 2026-10-05：inline=True的MX反例恢复正确混合导数，SX调用报eval_sx Low未实现，不是可直接应用的修复。显式展开最后轴的SX三变量反例alpha*beta*delta恢复正确舵偏效能及对alpha/beta的混合导数。建议修复core CasADi资源lowering并增加公开声明到外层AD的回归，保持表值、一阶效能、节点右胞与端胞外推。尚未实施修复，也未完成真实GTM节点两侧与全部后端的正式验收。

## 历史进展
