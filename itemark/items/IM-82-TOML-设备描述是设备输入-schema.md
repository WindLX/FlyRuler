---
id: IM-82
kind: fact
group: stick
title: TOML 设备描述是设备输入 schema
source: packages/fly_stick/src/inner/description.rs:34-207
source_kind: 源码
verification: verified
---

## 事实陈述

每台设备由 `devices/<Vendor>/<model>.toml` 描述，声明 `device_name` 与 axes/buttons/hats 的 code 和可选 alias。`DeviceDescription::from_toml` 解析它，`build_state()` 按描述里声明过的 code 生成零初值状态表，所以 TOML 同时是「这台设备有哪些输入」的 schema 事实源。别名到 code 的映射由 `JoystickState` 在输出侧完成，描述文件只提供数据。
