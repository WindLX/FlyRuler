# fr_evtol（实验性）

`fr_evtol` 是用于探索 eVTOL 执行机构、推进/气动和六自由度组合方式的实验性模型。它遵守 FlyRuler 的 SI、NED/FRD 与 scalar-first quaternion 约定，并复用 std `RigidBody6DOFQuaternion`。

该模型当前不提供外部参考轨迹兼容承诺，接口、参数布局和数值行为仍可能变化。不要把它作为稳定基准、飞行验证模型或发布接口；需要稳定工作流时优先使用 [fr_quad](/guide/models/fr-quad)、[fr_gtm](/guide/models/fr-gtm) 或 [fr_f16](/guide/models/fr-f16)。

## 当前可用检查

```bash
cd models/fr_evtol
just setup
just example-inspect
just example-simulate
```

当模型实现变化时，应以其实际 examples、完整路径布局和局部数值测试为准；文档不会将未冻结的气动、控制或参考行为表述为稳定契约。
