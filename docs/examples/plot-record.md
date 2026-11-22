# 从记录画两条曲线

在 FlyRuler 源码工作区根目录执行下面的命令。它生成两条爬升轨迹，先从内存画线，再从磁盘读回，最后把同一份样式应用到两张图。

```bash
uv run packages/fly_ruler/examples/std/plot_record.py --output results/plot-record
```

示例用同一模型记录两个独立 batch，先从内存 Recorder 画线，再把 `climb.parquet` 与 `climb_metadata.json` 交给不带 `model=` 的 Loader。记录列与 batch 的选择都写在 Python 中：

<<< @/../packages/fly_ruler/examples/std/plot_record.py#plot-record-view

脚本还会生成 `appearance.py`，加载其中的 Presentation 并应用到从落盘数据重建的 View，再启动真实服务核对曲线和样式。末行 JSON 给出两条曲线、51 个采样点及往返结果；加 `--show` 可以交互查看。省略 `--output` 时在临时目录运行并清理产物。

查看其他图形布局和交互见[绘制与比较曲线](/guide/observe/plot)。
