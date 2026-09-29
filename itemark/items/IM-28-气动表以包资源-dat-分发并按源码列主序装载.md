---
id: IM-28
kind: fact
group: f16
title: 气动表以包资源 .dat 分发并按源码列主序装载
source: models/fr_f16/src/fr_f16/aero_data.py:21
source_kind: 源码
verification: verified
---

## 事实陈述

F-16 气动与几何数据以 `.dat` 文本作为包资源随 `fr_f16.data` 分发，由 `aero_data.py` 的加载器读取。一维向量按空白分隔解析，气动张量在装载时按 Fortran（列主序）`reshape`，以保留 pyf16 源码的 C 列主序索引约定。查表轴名常量集中在此定义，供气动块构造插值器时引用。
