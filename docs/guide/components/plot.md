# Plot：用 Python 定义曲线，在浏览器中比较

Plot 是 `fly_ruler_std.runtime.plot` 提供的交互绘图工具。Python 负责读取、选择和计算数据；浏览器负责曲线比较、面板组织和样式调整。网页随 `fly-ruler` 安装，不需要 Node、Deno、Matplotlib 或独立绘图程序。

## 从两条数组曲线开始

```python
import numpy as np
from fly_ruler_std.runtime import plot

view = plot.View(columns=1)
panel = view.panel("response", title="响应比较", x_label="时间 / s", y_label="输出")
t = np.linspace(0, 10, 1000)
panel.line("baseline", x=t, y=1 - np.exp(-t), label="基准")
panel.line("candidate", x=t, y=1 - np.exp(-2 * t), label="候选", line="dashed")
plot.serve(view)
```

把代码存为 `compare.py`，运行 `uv run compare.py`。默认打开浏览器并阻塞，Ctrl+C 关闭服务后返回调用者；不再提供 Plot 命令行启动器。

每条曲线都有整个 View 内唯一的标识，显示标签和面板归属可以改变，标识保持不变。数据是等长的一维数值 x/y，曲线间不必共用采样时刻；一般 XY 轨迹保持原始顺序，不自动排序、插值、对齐或归零。`marker=True` 显示标记，`step="end"` 等设置阶梯线，非有限数据产生断点。

## 多面板、颜色与横轴联动

通过 `view.panel()` 新建面板。相同运行跨面板设置相同 `color_group`，获得相同默认颜色；单曲线的 `color` 可以覆盖它。前端重排不重新分配颜色。

面板默认独立。相同单位的时间面板显式设置 `x_link="time"` 后共享横轴缩放范围；浏览器属性栏可以加入或退出该组。不会自动换算单位。手动修改横轴范围会替换当前缩放窗口，并同步到同组面板；清空上下界可恢复自动范围。

对数横轴只显示 x 大于零的有限样本，自动范围覆盖这些样本的完整横轴区间。显式上下界也必须大于零；没有正值样本时，面板会显示提示。与线性面板联动时，共享窗口中非正的部分不进入对数横轴。

左侧只列出 Python 已提供的面板和曲线：勾选控制可见性，点击曲线后在右侧修改标签、颜色、线宽、线型、标记、阶梯和左右轴归属。可以移动曲线、拆分或合并面板、调整面板顺序、列数和高度。右侧也能编辑标题、坐标轴标签、范围、刻度和图例。缩放或平移会按当前范围重新获取细节；选中曲线后点击图内，会查询该坐标附近原始样本的精确读数。读数标明所属曲线，切换曲线后清除，需重新点击查询。

## 从 Record 画线

```python
from fly_ruler_std.runtime import plot
from fly_ruler_std.runtime.record import Loader

loader = Loader("./results", filename="simulation_data")
view = plot.View(columns=1)
panel = view.panel("height", x_label="时间 / s", y_label="高度 / m")
panel.record_line("run.height", source=loader, y="y:height", batch=0)
plot.serve(view)
```

按完整记录列读取无需编译模型。列名以 `loader.get_dataframe().columns` 或 `recorder.get_dataframe().columns` 为准；这里的完整列名包含类别与分量，不自动改写为模型端口路径。`source` 也接受内存中的 Recorder，无需先保存文件。默认 x 为原始 `time`，可通过 `x=` 选择其他列；多 batch 必须显式选择，向量分量写完整列名，例如 `x:position[2]`。数值计算、单位换算和时间对齐在 Python 中完成，再交给 `line()`。

Loader 原有的模型辅助路径和形状解析仍通过 `model=` 使用，见[记录与回读](std/03-record.md)。

### 运行完整的 Record 与配置复用示例

```bash
uv run packages/fly_ruler/examples/std/plot_record.py --output results/plot-record
```

示例用同一模型记录两个独立 batch，先从内存 Recorder 画线，再把 `climb.parquet` 与 `climb_metadata.json` 交给不带 `model=` 的 Loader。记录列与 batch 的选择都写在 Python 中：

<<< @/../packages/fly_ruler/examples/std/plot_record.py#plot-record-view

脚本还会生成 `appearance.py`，加载其中的 Presentation 并应用到从落盘数据重建的 View，再启动真实服务核对曲线和样式。末行 JSON 给出两条曲线、51 个采样点及往返结果；加 `--show` 可以交互查看。省略 `--output` 时在临时目录运行并清理产物。

## 把网页调整带回 Python

点击“导出 Python”，下载 `appearance.py`。它只包含最终的 `Presentation`：面板布局、曲线归属、可见性、实际颜色、样式、坐标轴和联动关系，不包含数组或数据选择代码。勾选“包含当前缩放”才会把临时缩放写入配置。

下载的文件与示例通过 `view.presentation.python()` 生成的文件具有相同结构。在重新构建曲线后应用：

```python
from appearance import presentation

view.apply(presentation)
plot.serve(view)
```

应用配置后，已移除面板的旧句柄不能继续添加曲线，会抛出 `ValueError`；仍存在的面板句柄可继续使用，也可通过 `view.panel()` 新建面板。

配置通过稳定曲线标识匹配新的数组。引用缺失时整体报错，原视图不变；新增加且未被引用的曲线保留原位置和样式。导出不会改写原分析脚本，也不生成 Matplotlib 代码。

## Notebook 与数据生命周期

```python
server = plot.start(view, open_browser=False)
print(server.url)
# 继续执行其他 Python 工作
server.close()
```

`start()` 在服务就绪后返回，默认由系统分配端口；也支持 `with plot.start(...) as server:`。`serve()` 默认端口 18000；显式端口被占用时直接报错。Graph 使用 18001，可同时启动。

数据在启动时成为固定快照，不自动跟随文件或 Recorder 更新。不同浏览器标签页共享该数据，但各自独立调整呈现，不会自动写回 Python 对象。完整数组留在 Python，浏览器按需获取显示分辨率的二进制数据。

数组绘图示例为 `packages/fly_ruler/examples/std/plot.py`，包含多面板、阶梯/标记、XY 回环和百万点数据；Record 与配置往返示例为 `packages/fly_ruler/examples/std/plot_record.py`。两者加 `--show` 均可打开网页。实现与协议见[开发者说明](../../dev/components/plot.md)，接口见 [Python API](../../api/std/runtime/plot/index.md)。
