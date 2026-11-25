# fly_ruler_std.runtime.graph

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

在浏览器中查看编译模型或磁盘产物的只读拓扑。

```python
from fly_ruler_std.runtime import graph

graph.serve(model)
```

## 公开成员

| 名称                          | 类型 | 定义位置 |
| ----------------------------- | ---- | -------- |
| [`GraphServer`](#graphserver) | 类   | 本页     |
| [`serve`](#serve)             | 函数 | 本页     |
| [`start`](#start)             | 函数 | 本页     |

## 定义

<a id="graphserver"></a>

### `GraphServer`

```python
class GraphServer(_WebServer)
```

已启动的Graph服务，公开url、close与上下文管理。

<a id="graphserver-name"></a>

#### `name`

```python
name = 'Graph'
```

服务日志与错误信息中的领域名称。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/graph/server.py:12`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/graph/server.py:9`

<a id="serve"></a>

### `serve`

```python
def serve(source: GraphSource, *, host: str = '127.0.0.1', port: int = 18001, open_browser: bool = True, print_url: bool = True) -> None
```

阻塞查看模型；Ctrl+C关闭服务，不退出调用进程。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source</code> | <code>GraphSource</code> | <code>—</code> | 编译模型或磁盘产物路径。 |
| <code>host</code> | <code>str</code> | <code>'127.0.0.1'</code> | 监听地址，默认仅本机。 |
| <code>port</code> | <code>int</code> | <code>18001</code> | 监听端口，0由系统分配，固定端口冲突直接报错。 |
| <code>open_browser</code> | <code>bool</code> | <code>True</code> | 就绪后是否打开浏览器。 |
| <code>print_url</code> | <code>bool</code> | <code>True</code> | 是否向标准错误输出启动提示和就绪后的实际访问地址。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/graph/server.py:46`

<a id="start"></a>

### `start`

```python
def start(source: GraphSource, *, host: str = '127.0.0.1', port: int = 0, open_browser: bool = True, print_url: bool = True) -> GraphServer
```

后台启动只读拓扑服务，就绪后返回；错误直接交给调用者。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source</code> | <code>GraphSource</code> | <code>—</code> | 编译模型或磁盘产物路径。 |
| <code>host</code> | <code>str</code> | <code>'127.0.0.1'</code> | 监听地址，默认仅本机。 |
| <code>port</code> | <code>int</code> | <code>0</code> | 监听端口，0由系统分配，固定端口冲突直接报错。 |
| <code>open_browser</code> | <code>bool</code> | <code>True</code> | 就绪后是否打开浏览器。 |
| <code>print_url</code> | <code>bool</code> | <code>True</code> | 是否向标准错误输出启动提示和就绪后的实际访问地址。 |

**返回**

| 类型                     | 说明                                           |
| ------------------------ | ---------------------------------------------- |
| <code>GraphServer</code> | 具有url、close与上下文管理能力的就绪服务句柄。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/graph/server.py:16`

## 签名类型说明

以下别名用于解释参数与返回值，不是本包的公开导出对象。

| 内部别名 | 类型定义 |
| --- | --- |
| <code>GraphSource</code> | <code>type GraphSource = InspectableModel \| ModelProgram \| TargetProgram[object] \| str \| Path</code> |
