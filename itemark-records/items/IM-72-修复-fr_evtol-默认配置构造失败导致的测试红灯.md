---
id: IM-72
kind: work
group: evtol
title: 修复 fr_evtol 默认配置构造失败导致的测试红灯
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

修复 `models/fr_evtol` 默认配置构造失败，使该子仓 `just test` 恢复绿灯。

## 验收

- `models/fr_evtol` 的 `uv run pytest tests/ -q` 全部通过，不再出现 `ValidationError: eVTOLPlantConstants / RPMMax / Field required`。
- 为 `RPMMax` 选定明确的默认值或改为显式必填参数，并在 `fly_ruler_docs` 的 eVTOL 页面同步该参数。
- 若旋翼数据确为 5 组而系统只暴露 4 通道 actuator，需同时澄清通道数与旋翼数的对应关系，避免默认值构造不一致重复出现。

## 当前下一步

确认 `eVTOLPlantConstants.RPMMax` 的设计意图（单值上限还是每桨列表），再决定补默认值还是补必填参数。
