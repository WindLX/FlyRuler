# __MODEL_TITLE__ 模型

这是可推进、可观察、可保存恢复的刚体基线：一阶推进、标准重力和 quaternion EOM。没有气动模型，不表示可平飞或已配平的完整飞机。

```bash
just setup
just check
just test
just example-inspect                     # 打开 Graph；Ctrl+C 退出
just example-inspect --no-graph          # 打印后退出
just example-inspect --no-open-browser --port 18002
just example-inspect --output build/inspection
uv run fr-graph serve build/inspection/model
just example-simulate --output results/baseline
just example-artifacts
just build
```

本模板要求包含新阶段对象接口的 SDK（fly-ruler>=0.3.5）；本地候选验收应使用单独环境，不降低正式依赖下限。

Graph 随 fly-ruler 安装，不需单独安装 fr-graph/fr-plot。inspect 准备并保存 ModelProgram，无需绑定运行模型即可展示拓扑。无 --output 时临时文件存活到 Graph 关闭；显式目录保留结果且不覆盖已有模型。`just test-examples` 是非交互入口。

## 职责与使用契约

- components/propulsion.py：推进局部配置与一阶响应。
- components/body.py：刚体局部配置、共享质量与派生惯量。
- config.py：只聚合组件配置，不反向参与组件实现。
- system.py：实例、接线、载荷合成；不做初始化或录制。
- layout.py：可重定位路径和13通道观测语义，不缓存切片。
- init.py：物理初态、命令打包与主机观测；支持嵌套实例。

内部使用 SI、NED/FRD、scalar-first BODY→NED quaternion。根输入 throttle 为归一化单通道；根 y 顺序是 NED位置3（m）、NED速度3（m/s）、四元数4、FRD角速率3（rad/s）。x存储14维、xdot切空间13维；维数以实际 SDK 布局为准。Root.mass::mass_kg 是刚体和重力共用的质量参数（kg），惯量由不可变配置显式派生；推进力和重力通过具名 effects 读取，命令不重复拼入 y；无噪声时不生成重复 clean_y。

初始化不隐式归一化姿态；未指定状态/参数沿用声明默认。普通物理初态函数接受主机值，不用作 JAX tracing 内的函数。记录时间和状态由循环显式维护。

仓库默认独立使用公开 fly-ruler>=0.3.5、自有 uv.lock/.venv。只有明确选择加入 FlyRuler uv workspace 时才登记 workspace member；脚本不修改父仓配置。添加 aero/wind/sensors/资源时按所有权扩展，不复制 std 方程或 GTM 的固定通道。资源模型还应验证安装包的数据读取。
