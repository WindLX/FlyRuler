# fly_ruler_docs.server

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

内置多页文档的路由和后台 HTTP 服务生命周期。

## 公开成员

| 名称                        | 类型 | 定义位置 |
| --------------------------- | ---- | -------- |
| [`DocsServer`](#docsserver) | 类   | 本页     |
| [`serve`](#serve)           | 函数 | 本页     |
| [`start`](#start)           | 函数 | 本页     |

## 定义

<a id="docsserver"></a>

### `DocsServer`

```python
class DocsServer
```

已就绪的文档服务句柄，由 start 创建，不直接构造。

通过 close 或退出上下文释放监听、后台线程和静态资源。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>url</code> | <code>str</code> | 已就绪服务的实际浏览地址，包含系统分配的端口。 |

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>with 进入</code> | <code>&#95;&#95;enter&#95;&#95;</code> | 返回已经就绪的服务，不重复启动。 |
| <code>with 退出</code> | <code>&#95;&#95;exit&#95;&#95;</code> | 退出上下文并关闭服务。 |

<a id="docsserver-url"></a>

#### `url`

```python
url: str
```

服务的实际浏览地址，端口由监听 socket 确定。

**返回**

| 类型             | 说明                                   |
| ---------------- | -------------------------------------- |
| <code>str</code> | 包含协议、主机和实际端口的 HTTP 地址。 |

实现位置：`packages/fly_ruler/python/fly_ruler_docs/server.py:83`

<a id="docsserver-close"></a>

#### `close`

```python
def close() -> None
```

停止服务并等待线程退出；可重复调用。

**异常**

| 类型                      | 说明                                            |
| ------------------------- | ----------------------------------------------- |
| <code>RuntimeError</code> | HTTP 服务线程发生错误，原始异常保留在异常链中。 |

实现位置：`packages/fly_ruler/python/fly_ruler_docs/server.py:118`

实现位置：`packages/fly_ruler/python/fly_ruler_docs/server.py:44`

<a id="serve"></a>

### `serve`

```python
def serve(*, host: str = '127.0.0.1', port: int = 0, open_browser: bool = True, print_url: bool = True) -> None
```

阻塞浏览内置文档，Ctrl+C 关闭服务后返回调用方。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>host</code> | <code>str</code> | <code>'127.0.0.1'</code> | 监听主机，默认仅本机。 |
| <code>port</code> | <code>int</code> | <code>0</code> | TCP 端口，0 由系统分配，显式端口冲突直接报错。 |
| <code>open_browser</code> | <code>bool</code> | <code>True</code> | 服务就绪后是否打开默认浏览器。 |
| <code>print_url</code> | <code>bool</code> | <code>True</code> | 是否向标准错误输出启动提示和就绪后的实际访问地址。 |

**异常**

| 类型                           | 说明                                   |
| ------------------------------ | -------------------------------------- |
| <code>FileNotFoundError</code> | 发行包未包含内置站点。                 |
| <code>ValueError</code>        | 端口不在 0 到 65535 之间。             |
| <code>OSError</code>           | 主机绑定或监听失败，包括显式端口冲突。 |
| <code>RuntimeError</code>      | 后台服务启动或运行失败。               |

实现位置：`packages/fly_ruler/python/fly_ruler_docs/server.py:248`

<a id="start"></a>

### `start`

```python
def start(*, host: str = '127.0.0.1', port: int = 0, open_browser: bool = True, print_url: bool = True) -> DocsServer
```

后台启动内置文档站点，确认就绪后返回句柄。

不执行示例，不需要源码仓库或前端构建工具。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>host</code> | <code>str</code> | <code>'127.0.0.1'</code> | 监听主机，默认仅本机。对外监听时需自行限制访问范围。 |
| <code>port</code> | <code>int</code> | <code>0</code> | TCP 端口，0 表示系统分配；显式端口冲突直接报错。 |
| <code>open_browser</code> | <code>bool</code> | <code>True</code> | 就绪后是否打开默认浏览器；打开失败时日志给出地址。 |
| <code>print_url</code> | <code>bool</code> | <code>True</code> | 是否向标准错误输出启动提示和就绪后的实际访问地址。 |

**返回**

| 类型                    | 说明                                       |
| ----------------------- | ------------------------------------------ |
| <code>DocsServer</code> | 提供 url、close 和上下文管理的已就绪服务。 |

**异常**

| 类型                           | 说明                                   |
| ------------------------------ | -------------------------------------- |
| <code>FileNotFoundError</code> | 发行包未包含内置站点。                 |
| <code>ValueError</code>        | 端口不在 0 到 65535 之间。             |
| <code>OSError</code>           | 主机绑定或监听失败，包括显式端口冲突。 |
| <code>RuntimeError</code>      | 后台服务启动或运行失败。               |

实现位置：`packages/fly_ruler/python/fly_ruler_docs/server.py:156`
