# Continuous Systems

连续系统类 Block 提供线性动态系统的多种数学形式。

## Block 列表

| $\mathrm{Block}$                                               | 输入形式           | 是否支持时变 | 是否支持 MIMO |
| --------------------------------------------------- | ------------------ | ------------ | ------------- |
| [StateSpace](/guide/blocks/continuous-systems/state-space)             | A, B, C, D 矩阵    | 是           | 是            |
| [TransferFunction](/guide/blocks/continuous-systems/transfer-function) | num, den 多项式    | 否           | 否 (SISO)     |
| [Integrator](/guide/blocks/continuous-systems/integrator)              | 状态导数           | 是           | 是 (多维)     |
| [Derivative](/guide/blocks/continuous-systems/derivative)              | 输入信号           | tau 固定     | 是 (多维)     |
| [ZeroPole](/guide/blocks/continuous-systems/zero-pole)                 | $\mathrm{zeros}$, $\mathrm{poles}$, $\mathrm{gain}$ | 否           | 否 (SISO)     |

## 选择指南

- **需要运行时修改系统动态** → `StateSpace`（A/B/C/D 作为参数，每步可更新）
- **已知传递函数系数** → `TransferFunction`（Config 固定，无需参数端口）
- **根轨迹/极点配置设计** → `ZeroPole`（直接配置零极点和增益）
- **纯信号累加** → `Integrator`（支持限幅）
- **信号变化率估计** → `Derivative`（含滤波）

## 相关页面

- [Actuators](/guide/blocks/actuators/)
- [linear_system](/guide/libs/linear_system/)
