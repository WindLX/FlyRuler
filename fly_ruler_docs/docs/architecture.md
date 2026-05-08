# 系统架构

FlyRuler 当前采用“核心内核 + Python 标准库 + 本地工具链”的三层结构。

## 总体视图

```text
User / Engineer
   │
   ├── fly_ruler_plot
   │      读取 Parquet 结果并可视化
   │
   └── fly_ruler_std
          建模、运行、记录
             │
             ▼
        fly_ruler_core
          拓扑、分析、编译、绑定
```

## 分层职责

### 1. `fly_ruler_core`

负责：

- 拓扑数据结构
- 连接与端口建模
- 路由、布局、调度分析
- Python 绑定

### 2. `fly_ruler_std`

负责：

- 标准 Block
- 后端抽象
- 积分器与运行时
- Recorder
- 示例与测试

### 3. `fly_ruler_plot`

负责：

- 发现仿真输出数据
- 查询 Parquet 结果
- 在浏览器中可视化曲线与批次

## 数据流

1. 使用 `fly_ruler_std` 定义系统
2. 调用 `fly_ruler_core` 编译模型
3. 运行时推进仿真
4. `Recorder` 输出 Parquet
5. `fly_ruler_plot` 读取并展示结果

## 当前边界

当前主线不包括：

- 旧版 Python-only core
- Link 编辑器重建线
- Python Web API 形式的 plot 服务
