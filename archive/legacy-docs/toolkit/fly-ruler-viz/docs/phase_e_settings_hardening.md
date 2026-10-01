# Phase E — 本地可视化设置与应用完善

Proto runtime 设置已经提前完成，不再属于 Phase E：它使用 `user://fly-ruler-viz.toml`，覆盖 transport、management、snapshot、stale、playback limits 和 logging，并通过 Apply & Restart 事务式生效。

Phase E 只处理 Godot 本地视觉偏好：

- 画质、分辨率、全屏、VSync、阴影和雾。
- 默认相机、灵敏度和 framing 偏好。
- HUD 可见性、缩放与布局。
- 键位自定义、无障碍与本地化。
- 启动画面、错误历史、用户指南和打包发布体验。

这些设置将使用独立的 Godot 本地配置，不得写入 Proto runtime TOML，也不得重新实现 Web management 的回放和会话功能。Phase E 继续使用 typed GDScript，不引入 C#/Mono。
