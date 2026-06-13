# 函数库

`fly_ruler_std.libs` 提供与 Block 配合使用的工程函数，覆盖坐标变换、姿态表示、标准大气、线性系统分析和单位换算。

## 库列表

| 库                                          | 主要功能                                                         |
| ------------------------------------------- | ---------------------------------------------------------------- |
| [atmosphere](/guide/libs/atmosphere)        | US Standard Atmosphere 1976 大气性质计算                         |
| [coordinates](/guide/libs/coordinates)      | NED/BODY/STABILITY/WIND 坐标变换、气动角、航迹角、大地坐标换算   |
| [rotation](/guide/libs/rotation)            | 四元数运算：乘除、归一化、导数、Euler/DCM 互转                   |
| [linear_system](/guide/libs/linear_system/) | 线性系统分析、综合与变换：可控可观性、极点、LQR、c2d、平衡实现等 |
| [units](/guide/libs/units)                  | 长度/速度/力/压力/温度等航空工程常用单位换算                     |

## 典型使用

| 任务                     | 推荐库                                            |
| ------------------------ | ------------------------------------------------- |
| 机体系速度 → 迎角/侧滑角 | `coordinates.body_vel_to_aero()`                  |
| 四元数 → Euler 角        | `rotation.Quaternion.to_euler()`                  |
| 高度 → 大气密度          | `atmosphere.atmos76()`                            |
| 状态空间 → 传递函数      | `linear_system.tf2ss()` / `linear_system.ss2tf()` |
| LQR 控制器增益           | `linear_system.lqr()`                             |
| ft → m                   | `units.Length.ft_to_m()`                          |

## 相关页面

- [Modeling Conventions](/guide/conventions)
- [Block 总览](/guide/blocks/)
