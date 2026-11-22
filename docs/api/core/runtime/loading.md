# fly_ruler_core.runtime.loading

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

绑定已有目标文件并创建执行实例。

## 公开成员

| 名称                              | 类型     | 定义位置 |
| --------------------------------- | -------- | -------- |
| [`bind`](#bind)                   | 函数     | 本页     |
| [`LoadedRuntime`](#loadedruntime) | 类型别名 | 本页     |

## 定义

<a id="bind"></a>

### `bind`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>bind(value: str \| Path \| TargetProgram[object], *, backend: BackendRuntime[ArrayT])</code> | <code>RuntimeInstance[ArrayT]</code> |
| <code>bind(value: TargetProgram[None])</code> | <code>LoadedRuntime</code> |
| <code>bind(value: TargetProgram[RuntimeT])</code> | <code>RuntimeT</code> |
| <code>bind(value: str \| Path)</code> | <code>LoadedRuntime</code> |

将已有目标程序或保存路径绑定为可执行实例。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>str \| Path \| TargetProgram[object] \| TargetProgram[None] \| TargetProgram[RuntimeT] \| str \| Path</code> | <code>—</code> | 目标程序、保存的目标目录或 manifest 路径。 |
| <code>backend</code> | <code>BackendRuntime[ArrayT]</code> | <code>—</code> | 自定义 Python 目标的执行提供者；名称和数值选项须与保存目标一致。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>RuntimeInstance[ArrayT] \| LoadedRuntime \| RuntimeT</code> | 拥有独立执行资源、并保留目标文件闭包的运行实例。 |

**异常**

| 类型                           | 说明                                  |
| ------------------------------ | ------------------------------------- |
| <code>ValueError</code>        | 目标文件、提供者、依赖或 ABI 不匹配。 |
| <code>FileNotFoundError</code> | 所需生成文件缺失。                    |

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/loading.py:40`

<a id="loadedruntime"></a>

### `LoadedRuntime`

```python
type LoadedRuntime = RuntimeInstance[NumpyArray] | RuntimeInstance[JaxArray] | CasadiModel | NativeModel | BatchModel[NumpyArray]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/loading.py:21`
