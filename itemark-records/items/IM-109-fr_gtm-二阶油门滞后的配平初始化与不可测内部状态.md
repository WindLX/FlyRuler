---
id: IM-109
kind: fact
group: gtm
title: fr_gtm 二阶油门滞后的配平初始化与不可测内部状态
source: 官方:https://github.com/nasa/GTM_DesignSim gtm_design/gtm_design.slx；NASA/TM-2011-217169 正文 14-15 页
source_kind: 官方
verification: verified
---

## 事实陈述

二阶油门滞后的配平一致初值为 `x_{e,★} = -A⁻¹B δ_★`，默认矩阵下等于 `[0, δ_★/0.7314]`，满足 `C x_{e,★} = δ_★` 且 `ẋ_{e,★} = 0`。只把输出置成 `δ_★`、把两个内部状态都置零会人为制造一段推力暂态。两个内部状态由该实现定义，不能都称作油门位置或转速，且不进入 `feedback_y`。
