# Phase B — 托管 Web Management 与共享时间线

## 决策

Godot 不开发第二套 replay、session、series、save/load/clear UI。`fly_ruler_proto` 内置 Web 控制台是这些能力的唯一用户界面，viz 只负责托管静态资源、打开浏览器入口和管理 runtime 启动配置。

## Godot 职责

- 通过 `FlyRulerRuntime` 同时启动 UDP 和 HTTP/WebSocket management。
- 从 `user://fly-ruler-viz.toml` 读取 management 开关、监听地址、数据目录、Web 根目录和 WebSocket 发布频率。
- 在设置面板提供 Open Web Console，使用 runtime 实际绑定地址打开同源控制台。
- 继续消费 immutable frame snapshot；Web 执行 seek/play/load/clear 后，Godot 根据下一帧 cursor/revision 更新画面并重置插值。
- runtime 配置重启时清空飞机视觉、选择和相机 target，等待新连接产生 snapshot。

## Web 职责

- timeline 的 live/pause/seek/play/step/speed。
- session 的 save/load/clear、workspace 和 series 查询。
- HTTP/WebSocket 错误展示与异步 operation 状态。

## 验收

- `http://127.0.0.1:18003/` 由 Godot 内嵌 runtime 托管，不启动独立 daemon。
- Web 和 3D snapshot 使用同一个 `PlaybackController`，revision/cursor 始终一致。
- Godot 工程中不存在 playback toolbar、session browser 或对 management REST API 的重复封装。

设置面板在 1280×720 下保持完整操作区，较低优先级字段通过内部滚动访问；同一布局已验证 1920×1080 和 2560×1440：

![Proto runtime settings](images/settings/proto-runtime.png)
