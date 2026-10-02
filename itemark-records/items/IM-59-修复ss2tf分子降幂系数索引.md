---
id: IM-59
kind: work
group: std
title: 修复ss2tf分子降幂系数索引
status: done
completion_note: 动态分子项按降幂索引k+1写入，保持接口与原算法，最终发行包含正确系数。
completion_evidence: tests/std/libs/test_ss2tf_coefficients.py先失败后通过，与原test_linear_system合计45项；examples/std/linear_design.py 27公开函数/标准形往返/频响；packages/fly_ruler/build/reports/python-release-final/final-evidence.json：六格及glibc2.28包含ss2tf断言。
---

## 目标

修复 ss2tf 的动态分子降幂系数索引，保证状态空间转传递函数与标准形、直接频率响应一致。关联 IM-24、IM-55；不改变公开签名和返回 shape。

## 验收

严格真传递函数分子 [0,1,3]，SISO 标准形往返及带直馈 MIMO 多个复频点响应正确；原线性系统回归、类型检查、新控制专题与最终 wheel 隔离验收通过。

## 当前下一步

修复完成；以后状态空间/传递函数回归同时检查分子、分母、C/D及频响，不只检查A/B。

## 进展

专题发现 H(s)=(s+3)/(s²+2s+4) 的 ss2tf 返回 [3,1,0]，原单测只检查分母/A/B，漏掉分子及 C/D。新 tests/std/libs/test_ss2tf_coefficients.py 两项先真实失败；核实 canonical.py 没有用户未提交修改后，把伴随多项式第 k 项的降幂索引改为 k+1，保留原 Faddeev-Leverrier 算法。新 SISO/MIMO 回归与原 test_linear_system 合计45项通过，相关Ruff通过。

## 历史进展

由已批准的完整示例覆盖触发；必须让最终发行验收覆盖修正，不能沿用之前候选的证据。
