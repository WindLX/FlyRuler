# fr_quad

NED/FRD 四旋翼模型：实测电机/推力标定、一阶电机、X 型载荷、四点滑橇、风和 19 通道传感器。默认近似悬停转速不是完整飞行配平点。

在本目录运行：

```bash
just example-simulate
just example-inspect             # 保存 ModelProgram，查看布局并打开 Graph
just example-inspect --no-graph  # 非交互检查
just check
just test
just test-examples
just build
```

`config.py` 聚合配置，`components/` 拥有局部参数与方程，`system.py` 只装配，`init.py` / `layout.py` 提供模型使用入口。根反馈是 `y` 与 `clean_y`（各 19 维）；状态从 `model.x` 读取，诊断从 `model.effects` 读取。`QuadPaths` 支持嵌套实例和父系统 I/O 转接。

完整用法见[用户手册](../../docs/guide/components/quad.md)，职责、推导与验收入口见[实现说明](../../docs/dev/components/quad.md)。
