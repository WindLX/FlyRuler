---
id: IM-85
kind: fact
group: std
title: 仿真记录 metadata 文件的精确字段契约
source: packages/fly_ruler/python/fly_ruler_std/runtime/record/recorder.py；packages/fly_ruler/python/fly_ruler_core/runtime/model.py；packages/fly_ruler/python/fly_ruler_core/runtime/batch.py
source_kind: 源码
verification: verified
---

## 事实陈述

记录同名 metadata 文件 <filename>_metadata.json 与 Parquet 同目录，顶层键为 timestamp、compiled_model、total_records、save_timestamp、columns。
compiled_model 由所绑定标量或批量模型的 dump() 产出，包含 backend、target、dt、n_x、n_u、n_y、n_e、execution_order、artifact_key；BatchModel 额外包含 batch_size，维度均按单实例计。
columns 是 Parquet 列名数组，元素为 batch、step、time 或 category:name[index]；系统列 batch/step/time 不属于变量。
Recorder 构造时记录 timestamp 与 compiled_model，save() 添加 total_records、save_timestamp、columns，再写 metadata 文件。artifact 目录路径不在 metadata 中；批量记录直接绑定 BatchModel 保留其 native_batch target 与自身 artifact_key。
