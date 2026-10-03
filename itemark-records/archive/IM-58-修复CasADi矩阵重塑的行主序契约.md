---
id: IM-58
kind: work
group: core
title: 修复CasADi矩阵重塑的行主序契约
status: done
completion_note: CasADi自然矩阵重塑统一按行主序处理，姿态转换三后端恢复一致；最终wheel覆盖修正。
completion_evidence: tests/core/test_reshape_order.py三后端；test_codegen_casadi合计27项；tests/examples/test_std_utilities.py七项（姿态/坐标三后端）；packages/fly_ruler/build/reports/python-release-final/final-evidence.json：六格CPython/pip/uv与glibc2.28隔离运行。
---

## 目标

修复 CasADi 表达式 reshape 的列主序泄漏，保持 FlyRuler 与 NumPy/JAX 的行主序契约；避免 Quaternion.from_matrix 与 RotationMatrix.to_quaternion 返回转置姿态。关联 IM-24 和 IM-55，不覆盖用户的 shape.py、正文或 region 修改。

## 验收

非对称矩阵→向量、矩阵→不同矩阵形状、往返、向量→矩阵及标量三个后端保持正确数值；姿态转换三后端严格数值回归通过；相关类型、原生/代码生成回归和最终 wheel 覆盖修复。

## 当前下一步

修复和发行验收完成；后续表达式变形保持行主序回归，源码生成指纹会区分新生成材料。

## 进展

新增 rotation 教学样例在 CasADi 上发现矩阵转四元数得到共轭：reshape_storage 对自然矩阵直接使用 ca.reshape，泄漏列主序。该文件没有用户未提交修改；协调者复用现有 flatten_storage，先显式构成行主序向量再按目标形状重塑。已新增 tests/core/test_reshape_order.py，三个后端的非对称矩阵重塑均通过；与现有 test_codegen_casadi 合计 27 项通过，相关 Ruff 通过。未放宽断言、未引入兼容层。

## 历史进展

在执行已批准的完整示例与发行准备时发现，源于跨后端表达式 lowering，而非姿态算法或矩阵存储布局的调整。
