# 四旋翼重构前行为参考

`pre_refactor_trajectory.npz` 从主仓提交 `586420c97f0ab6aebe62c7628a3d749c1ae83b37` 的原始四旋翼实现生成，使用当时工作区 SDK、NumPy、RK4、dt=0.005 s，记录 t=0…0.4 s 的 81 个采样点。它用于检查结构迁移是否保持已有行为，不替代独立物理判据，也不由日常测试重新生成。

两个工况均使用标称四点接触配置。`airborne` 为非零 NED 位移、yaw=0.4 rad、非零三轴速度/角速度、非对称转速和命令，并包含质量、惯量及载荷扰动；`ground` 从静态接触预压、零转速、四路 -1 指令开始。两者均输入 NED 风 (1,-0.5,0.2) m/s 和从 -1 到 1 等距的 19 路标准化噪声。

每个工况保存完整 x0/u/p，逐点 x、xdot、clean_y、measurement，以及按以下顺序拼接的诊断：mass、inertia（行主序）、wind_body、air_velocity_body、ground_force_body、ground_moment_body、ground_penetrations、ground_normal_forces、ground_longitudinal_forces、ground_lateral_forces、ground_contact_count。x/u/p 的完整路径和排序在本次重构中保持不变；测试显式把原根诊断映射到新的 effects 所有者。

更新物理方程或标定时，应先独立解释行为变化，再决定是否更新该参考。纯结构重构不能通过更新参考消除数值差异。
