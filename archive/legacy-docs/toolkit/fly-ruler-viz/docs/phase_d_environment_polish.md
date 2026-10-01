# 阶段 D — Vulkan 环境与地景

Phase D 采用 Godot 4.7 Forward+ 的工程写实风格：固定机场提供尺度基准，确定性循环地景提供连续运动参照，HDRI、雾和非地理群山负责远景融合。3D 世界只消费选择目标的位置，不读取 native snapshot，也不改变飞行高度或地理语义。

## 已实现架构

- `ReferenceWorld.tscn` 固定声明机场、25 个可复用 2 km 地景块、3×3 草地 patch、三层群山和工程网格。脚本只更新 MultiMesh transform、复用块坐标和质量参数，不动态搭建静态场景树。
- 地面使用世界空间双采样与 420 m/1.7 km macro variation；相机远离后逐渐关闭 albedo detail、normal 和 AO，避免平铺、摩尔纹和远距纹理闪烁。
- 道路使用沿道路局部轴向的 UV，并在中远距切换到低频粗糙度/颜色变化。道路、跑道、停机坪和建筑 footprint 是草木排除区。
- Quaternius Simple Nature Pack 的三种树与一种灌木经 Blender 统一接地点、米制高度和粗糙 PBR 材质，分布在田界树带中。25 个地景块复用固定 MultiMesh 节点；相同 chunk 坐标和 seed 始终得到相同布局。
- 程序化草地使用九个固定 80 m MultiMesh patch、alpha scissor 与顶点风摆。High 每 patch 2048 簇，Balanced 768 簇，Performance 关闭；patch 跨 80 m 网格时分帧重填。
- `HorizonBackdrop.tscn` 固定包含近丘、主山脉和远景环。封闭低多边形网格跟随所选飞机的 XZ 位置但不旋转、不碰撞、不投影；三套环境分别提供山体颜色并由高度雾融合山脚。

## 质量档

| 项目 | High | Balanced | Performance |
| --- | ---: | ---: | ---: |
| 树木预算 | 2400 | 900 | 240 |
| 树影距离 | 400 m | 关闭 | 关闭 |
| 草地范围参数 | 180 m | 100 m | 关闭 |
| 每 patch 草簇 | 2048 | 768 | 0 |
| 群山内/外半径 | 18/28 km | 14/21 km | 11/16 km |

质量档通过完整 `VisualQualityProfile` 传给地景子系统；用户不直接组合底层渲染开关。视觉配置继续保存到 `user://visual-settings.cfg`，与 Proto TOML 分离。

## 资源和复现

环境资源许可证与来源记录在 `assets/environment/ASSET_LICENSES.md`。树木 GLB 可用 `just build-vegetation-assets /absolute/path/to/SimpleNature/Blender` 从官方 Blender 源文件重建；项目不依赖运行时网络下载。

## 验证

- `just check`：Godot 4.7 项目和场景加载。
- `just test`：seed、负坐标、排除区、固定池、预算映射和群山闭环测试。
- `just visual-landscape-test`：机场、近地草木、晴朗/阴天和 15 km 离场截图矩阵，输出到 gitignored 的 `artifacts/visual/landscape/`。
- 截图测试输出 FPS、draw calls、render objects 和 VRAM。Balanced/High 的验收门槛分别为 1920×1080 四机 60 FPS、draw calls 小于 500、VRAM 小于 2 GB。

真实 DEM、卫星影像、交通、碰撞、体积云、动态天气、SDFGI 和电影特效不属于当前阶段。
