"""FlyRuler Std — Python 标准库。

建立在 fly_ruler_core 之上，提供建模、仿真与结果记录所需的标准组件与运行时工具。

子模块:
    blocks  — 标准 Block 库（physics, continous, discrete, actuator, wind）
    libs    — 数学与工程工具函数（rotation, coordinates, atmosphere, units,
              linear_system）
    runtime — 配平、线性化、记录器、数据加载
    codegen — CasADi → C++ 原生代码生成（可选，需要 casadi）
"""

__version__ = "0.1.0"
