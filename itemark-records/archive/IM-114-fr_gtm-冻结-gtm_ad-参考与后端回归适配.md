---
id: IM-114
kind: work
group: gtm
title: fr_gtm 冻结 gtm_ad 参考与后端回归适配
status: done
completion_note: 冻结 gtm_ad npz 不重新生成，25 维布局与新 26 维布局双向映射，只排除结构上必然不同的油门导数槽。
completion_evidence: models/fr_gtm/tests/test_reference.py 11 例通过（wind_low/wind_high/uncertainty_sensor 三例跳过第 16 槽）；tests/test_backends.py exit 0，jax 缺失跳过 5 例。
---

## 目标

冻结 gtm_ad 参考不重新生成，做 25 维布局与新布局的双向映射，并只排除结构上必然不同的油门导数槽。

## 验收

`tests/test_reference.py`、`tests/test_backends.py` 全绿；`wind_low` / `wind_high` / `uncertainty_sensor` 三例的油门导数槽排除原因写在测试 docstring 与 `docs/dev/components/gtm/03-verification.md`。

## 当前下一步

依赖 ticket 02 完成后推进。
