---
id: IM-40
kind: work
group: gtm
title: 同步GTM气动块的四元数矩阵接口
status: done
completion_note: 仅将气动块Quaternion.to_dcm同步为当前Quaternion.to_matrix；保留上游全部既有脏改动。关闭ground的研究模型与冻结参考核验通过。
completion_evidence: models/fr_gtm/src/fr_gtm/blocks/aero.py；pytest models/fr_gtm/tests/test_reference.py全部11例通过；gtm_fep/demo/longitudinal_demo.py --check-only通过；test_system.py另有3项GroundContact相关失败（fr.param只允许在block作用域），已报告且未扩展修改。
---

## 目标

同步 fr_gtm 气动块对重构后的 Quaternion.to_matrix 的显式调用，使 gtm_fep 研究 demo 可编译真实上游。只修改模型侧调用，不覆盖标准库已有脏改动，不添加兼容 shim。

## 验收

运行 fr_gtm/tests/test_system.py 与 gtm_fep/demo/longitudinal_demo.py --check-only，验证模型编译、平面投影及能量恒等式。按实际结果记录完成依据。
实际运行系统测试，三项地面模型测试失败；原因是既有GroundContact重构声明参数的作用域，不涉及本次气动接口同步。冻结gtm_ad参考全部通过。
