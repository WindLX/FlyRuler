---
id: IM-85
kind: fact
group: std
title: 仿真记录 metadata 文件的精确字段契约
source: packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py:146-176；packages/fly_ruler/python/fly_ruler_core/runtime/model.py:523-539
source_kind: 源码
verification: verified
---

## 事实陈述

记录同名 metadata 文件 `<filename>_metadata.json` 与 Parquet 同目录，顶层键恰为 timestamp、compiled_model、total_records、save_timestamp、columns。
compiled_model 由 `CompiledModel.dump()` 产出，键为 backend、target、dt、n_x、n_u、n_y、n_e、execution_order、artifact_key（旧版本可能缺 target）。
columns 是 Parquet 列名数组，元素形如 `batch`、`step`、`time` 或 `category:name[index]`；系统列 batch/step/time 不属于变量。
写入时机：`Recorder.__init__` 先播种 timestamp 与 compiled_model，`save()` 追加 total_records、save_timestamp、columns，再写 metadata 文件；产物路径（artifact 目录）不在 metadata 中。
