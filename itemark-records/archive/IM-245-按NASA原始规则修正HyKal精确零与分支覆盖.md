---
id: IM-245
kind: work
group: gtm
title: 按NASA原始规则修正HyKal精确零与分支覆盖
status: done
completion_note: 上游HyKal工程修正及本仓验证完成，可供下游从修正后的同一源重新编译true/pred；本事项不含下游编译或整集认证。
completion_evidence: models/fr_gtm/src/fr_gtm/components/aero.py:399-481；models/fr_gtm/tests/test_hykal.py；models/fr_gtm/build/hykal-upstream-20261107-W05Y3X（NASA源、red/green、check/test/build/examples日志及patch）。just check通过；just test 182 passed/7因缺PyTorch skipped；just build与test-examples/test-examples-stick通过；冻结NPZ及容差不变。
---

## 目标

恢复NASA GTM_DesignSim原始HyKal精确零判据及顺序覆盖；上游fr_gtm独占修改，下游gtm_fep由原会话负责，不改控制器或参考值。

## 验收

独立原规则对照覆盖±1e-10邻域/等号、斜缝、普通/零角速率、非零小分母、零分母和符号后端；运行fr_gtm正常检查，冻结差异先归因。

## 当前下一步

上游本轮完成。下游gtm_fep由主会话/原阶段B负责人从当前fr_gtm源声明重新编译true/pred并复核，不复用旧缓存或归档；不由本事项执行整集认证。

## 进展

已读取本仓规则、just入口与独立PyPI环境。NASA原SLX simulink/stateflow.xml及历史MDL 9ddd4745:47227一致：精确零排除；先P再R覆盖。新独立对照修改前8 failed/2 skipped（未装JAX），证据/tmp/fr_gtm_hykal_red.log。
- 2026-11-07：修正实现使用abs(x)>0的数值非零（已实测Signal ==/!=返回bool，不能用于数值比较），仅精确零分母替换为1；恢复R覆盖、原残差乘法顺序。NumPy/CasADi SX/MX/native/JAX 11项通过，含零分母符号Jacobian；just check通过。完整just test进行中。近90度角度换算ulp放大通过共享后端三角值隔离，独立标量分支/覆盖/残差/尺度对照不变，未放宽容差。
- 2026-11-07：完整UV_NO_SYNC=1 just test：182 passed、7 skipped（均为未安装PyTorch）；其中test_backends.py 23项、test_reference.py 12项通过，冻结NPZ及原容差未更改。just build成功（uv-build版本范围提示为已有构建警告）。修正源码可供下游从同一声明重新编译true/pred；离线示例检查进行中。证据归档于models/fr_gtm/build/hykal-upstream-20261107-W05Y3X，不覆盖旧运行。
离线test-examples及test-examples-stick全部通过（含simulate、disturbances、trim、backend-compare、inspect、ground及stick dry-run）；完整日志与源码差异已保存在本轮独立证据目录。仅fr_gtm四个目标文件及本事项记录发生受控修改，无提交/推送/发版。
- 2026-11-07：按用户授权完成fr_gtm本地提交379f3c389a0327fc28d592ed12f50fe8a0d7a237（fix(gtm): 恢复NASA HyKal精确零判据与分支覆盖），包含实现、独立回归及两篇相关说明。主仓同步子模块指针及本记录；不推送、不发布，无关ROS2改动不纳入。

## 历史进展
