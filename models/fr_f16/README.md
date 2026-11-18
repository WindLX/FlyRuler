# fr_f16

NASA/pyf16 HIFI F-16 模型：SI、NED/FRD、scalar-first BODY-to-NED 四元数，复用 std 刚体、作动器、风与接触算法。气动表随 wheel 分发。

```bash
just example-simulate
just example-inspect             # 保存 ModelProgram 并打开 Graph
just example-inspect --no-graph  # 非交互检查
just test-examples-stick         # 无手柄、无网络的运行检查
just check
just test
just test-examples
just build
```

`components/` 拥有局部配置与方程；`config.py` 聚合并显式注入共享几何；`system.py` 只装配；`init.py` / `layout.py` 提供物理初态、原生输入和可重定位路径；`resources.py` 校验包内表格。

初值用独立 `F16InitialCondition`，不放在编译配置。根反馈是 `clean_y/y`（各 23 维）和控制效能查询所需的 `moment_aero/control_actual`；状态读 x，载荷、大气、风与接触诊断读 effects。示例配平只约束作动器与 LEF 内部稳态。

详见[用户手册](../../docs/guide/components/f16.md)与[实现说明](../../docs/dev/components/f16.md)。
