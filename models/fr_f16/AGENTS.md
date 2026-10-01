# fr_f16

从 pyf16 移植的 HIFI F-16 模型，维持 NASA/pyf16 气动表和参考数值行为。

## 事实源与入口

- **约定**：命令以 `just --list` 为准；安装/格式化/构建使用 `just setup` / `just fmt` / `just build`，测试用 `just test-one <path>`，项目门 `just check` / `just test` / `just pre-commit`。
- **约定**：数值 smoke 为 `just example-inspect`、`just example-simulate`、`just example-backends`、`just example-trim`。
- `tests/` —— 冻结 trajectory reference 与跨 backend 回归

## 本目录特有边界

- **必须**：对外使用 SI、NED/FRD 和 scalar-first quaternion；reference 映射集中维护。
- **必须**：pyf16 表格轴顺序和单位转换变化带数值回归；冻结 trajectory 测试自包含，外部 pyf16 仅由生成脚本读取。
- **必须**：默认 atmosphere 变更同时覆盖 `pyf16` 和 `atmos76` reference。
- **必须**：NumPy、CasADi、native、JAX trajectory 保持一致，并记录 JAX x64 要求。
- **必须**：状态、参数和结果使用完整 FlyRuler path，刚体动力学复用 std 能力。
