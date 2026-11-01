# fly_ruler_std.runtime.graph

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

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
class GraphServer(server: uvicorn.Server, listener: socket.socket, host: str)
```

已启动的 Graph 服务；由 close 或上下文退出释放监听与后台线程。

通过 start 创建，不直接构造。服务在当前 Python 进程退出时结束。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>server</code> | <code>uvicorn.Server</code> | <code>—</code> | start 创建的内部 HTTP 服务器，不由调用者手工提供。 |
| <code>listener</code> | <code>socket.socket</code> | <code>—</code> | start 已绑定的内部监听 socket。 |
| <code>host</code> | <code>str</code> | <code>—</code> | 用于生成访问地址的监听主机。 |

**属性**

| 名称             | 类型             | 说明                       |
| ---------------- | ---------------- | -------------------------- |
| <code>url</code> | <code>str</code> | 已就绪服务的实际访问地址。 |

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>with 进入</code> | <code>&#95;&#95;enter&#95;&#95;</code> | 返回已启动服务，不重复启动线程。 |
| <code>with 退出</code> | <code>&#95;&#95;exit&#95;&#95;</code> | 退出上下文时等待服务关闭。 |

<a id="graphserver-__init__"></a>

#### `__init__`

```python
def __init__(server: uvicorn.Server, listener: socket.socket, host: str) -> None
```

保存已绑定的监听资源并准备后台服务线程，由 start 调用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>server</code> | <code>uvicorn.Server</code> | <code>—</code> | 内部 Uvicorn 实例。 |
| <code>listener</code> | <code>socket.socket</code> | <code>—</code> | 已绑定的监听 socket。 |
| <code>host</code> | <code>str</code> | <code>—</code> | 访问地址使用的主机名。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/graph/server.py:35`

<a id="graphserver-url"></a>

#### `url`

```python
url: str = f"http://{'[' + address + ']' if ':' in address else address}:{port}"
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/graph/server.py:51`

<a id="graphserver-close"></a>

#### `close`

```python
def close() -> None
```

停止接收连接并等待服务线程退出；可重复调用。

**异常**

| 类型                      | 说明                   |
| ------------------------- | ---------------------- |
| <code>RuntimeError</code> | 服务线程发生运行错误。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/graph/server.py:81`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/graph/server.py:21`

<a id="serve"></a>

### `serve`

```python
def serve(source: GraphSource, *, host: str = '127.0.0.1', port: int = 18001, open_browser: bool = True) -> None
```

阻塞查看模型，Ctrl+C 关闭服务并返回，不退出调用进程。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source</code> | <code>GraphSource</code> | <code>—</code> | 编译模型或产物/搜索目录路径。 |
| <code>host</code> | <code>str</code> | <code>'127.0.0.1'</code> | 监听地址。 |
| <code>port</code> | <code>int</code> | <code>18001</code> | 监听端口，默认 18001。 |
| <code>open_browser</code> | <code>bool</code> | <code>True</code> | 是否自动打开浏览器。 |

**异常**

| 类型                      | 说明                       |
| ------------------------- | -------------------------- |
| <code>OSError</code>      | 地址绑定或文件读取失败。   |
| <code>ValueError</code>   | 产物解析或完整性校验失败。 |
| <code>RuntimeError</code> | HTTP 服务运行失败。        |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/graph/server.py:186`

<a id="start"></a>

### `start`

```python
def start(source: GraphSource, *, host: str = '127.0.0.1', port: int = 0, open_browser: bool = True) -> GraphServer
```

后台启动 Graph，绑定失败或快照错误直接抛出，就绪后才返回。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source</code> | <code>GraphSource</code> | <code>—</code> | 编译模型、产物目录、清单或构建搜索目录。 |
| <code>host</code> | <code>str</code> | <code>'127.0.0.1'</code> | 监听地址，默认仅本机。 |
| <code>port</code> | <code>int</code> | <code>0</code> | 监听端口；0 由系统分配，不对固定端口静默重试。 |
| <code>open_browser</code> | <code>bool</code> | <code>True</code> | 就绪后打开浏览器；失败时警告并保留服务。 |

**返回**

| 类型                     | 说明                                           |
| ------------------------ | ---------------------------------------------- |
| <code>GraphServer</code> | 具有 url、close 和上下文管理能力的已启动服务。 |

**异常**

| 类型                      | 说明                       |
| ------------------------- | -------------------------- |
| <code>OSError</code>      | 地址绑定或文件读取失败。   |
| <code>ValueError</code>   | 产物格式或拓扑完整性错误。 |
| <code>RuntimeError</code> | HTTP 服务启动失败。        |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/graph/server.py:106`

## 签名类型说明

以下别名用于解释参数与返回值，不是本包的公开导出对象。

| 内部别名 | 类型定义 |
| --- | --- |
| <code>GraphSource</code> | <code>type GraphSource = InspectableModel \| str \| Path</code> |
