# fr_f16

`fr_f16` 是从 `pyf16` 移植的 HIFI F-16 模型。FlyRuler 对外使用 SI 单位、NED/FRD 坐标和 scalar-first SO3 quaternion；NASA/pyf16 气动表仍是数值兼容面，模型内部完成原始表格单位与公开 SI 量之间的转换。

## 模型边界

- 状态公开为 `pos_ned`、`vel_body`、`quat`、`omega_body`；控制为 `[thrust_N, elevator_rad, aileron_rad, rudder_rad]`。
- 默认使用 pyf16 的参考大气近似以保持数值兼容；需要标准大气时设置 `F16Config.atmosphere = "atmos76"`。
- 冻结 `pyf16` trajectory 覆盖 NumPy、CasADi、native 与可选 JAX 后端。JAX 需要 `JAX_ENABLE_X64=1`，且未安装时会跳过。

## 示例与联调

```bash
cd models/fr_f16
just check
just test
just example-inspect
just example-simulate
just example-disturbances
just example-trim
just example-backends
just setup-stick
just -- example-fly-stick --profile examples/fly_stick_profiles/t16000m.toml
```

`example-fly-stick` 默认通过 CasADi + std native codegen 运行，可用 `--backend numpy --no-proto` 或 `--backend casadi --no-proto` 调试 Python runtime。手柄和 proto 都是可选集成，不属于普通模型安装的必需依赖。

## 参考更新

常规 trajectory 测试使用包内冻结 `.npz`，不需要外部 checkout。仅在明确更新参考时设置 `PYF16_PATH` 并运行 `tests/generate_pyf16_backend_reference.py`。

## 相关页面

- [建模约定](/guide/conventions)
- [RigidBody6DOFQuaternion](/guide/blocks/physics/rigid-body-6dof)
- [Stick 工具](/guide/stick)
- [Proto Runtime API](/api/proto-api)
