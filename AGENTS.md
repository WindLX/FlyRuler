# fr_f16 工作指南

## 项目用途

`fr_f16` 是从 pyf16 移植的 HIFI F-16 模型，对外使用 SI 单位、NED/FRD 与 quaternion刚体状态，同时保持 NASA/pyf16 气动表和参考数值行为。

## 工具链与验证

- 查看命令：`just --list`；安装：`just setup`；格式化：`just fmt`；构建：`just build`。
- 局部测试：`just test-one <path>`；项目验证：`just check`、`just test`。
- 模型 smoke：`just example-inspect`、`just example-simulate`、`just example-backends`、`just example-trim`；交付前：`just pre-commit`。

## 本项目约束

- pyf16 HIFI 表格、输入轴顺序与单位转换是数值兼容面，不得转置或重排后无回归。
- 对外状态使用 NED/FRD、SI 单位和 scalar-first quaternion；reference 映射集中维护。
- 冻结 pyf16 trajectory 常规测试必须自包含；生成脚本才可访问外部 pyf16。
- 默认 atmosphere 的选择属于 reference 语义，变更需同时覆盖 `pyf16` 与 `atmos76`。
- 状态、参数和结果使用完整 FlyRuler path，刚体动力学复用 std 能力。
- NumPy、CasADi、native、JAX trajectory regression 必须保持一致并记录 JAX x64 要求。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。
- 对于核心数学物理类算法或者代码，一定要做出详细注释解释，并且在 `fly_ruler_docs` 里的相关文档进行深入解释和推导。