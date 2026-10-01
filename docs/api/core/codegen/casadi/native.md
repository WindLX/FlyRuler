# fly_ruler_core.codegen.casadi.native

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

生成、缓存、构建、恢复并加载 native Python 模块。

这里是 native 目标的完整实现。`api.py` 只做分发，`builder.py` 负责 CMake 进程边界，`ArtifactStore` 负责 manifest、校验和与文件锁。把这条生命周期放在一起，冷路径与热路径都能直接看清，无需引入按目标分层的类继承。

生成的 wrapper 暴露扁平的 C 兼容 ABI。FlyRuler 的公开向量是行主序，而 CasADi 内部按列主序存储矩阵；该转换已经在编译出的 CasADi 函数里完成，因此 wrapper 只需原样转发扁平缓冲区，不必重新解释模型形状。

## 公开成员

| 名称                                            | 类型     | 定义位置 |
| ----------------------------------------------- | -------- | -------- |
| [`NativeArray`](#nativearray)                   | 类型别名 | 本页     |
| [`generate_native_code`](#generate_native_code) | 函数     | 本页     |
| [`codegen_native`](#codegen_native)             | 函数     | 本页     |

## 定义

<a id="nativearray"></a>

### `NativeArray`

```python
type NativeArray = NDArray[np.float64]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/native.py:45`

<a id="generate_native_code"></a>

### `generate_native_code`

```python
def generate_native_code(model: CompiledModel[CasadiArray], spec: NativeCodegenSpec, output_dir: Path, module_name: str | None = None, reporter: _CompilationReporter | None = None) -> Path
```

落盘构建一个 native Python 模块所需的全部源码。

生成源码写入 `output_dir` 并返回该目录。CasADi 为每个生成函数报告整数与浮点工作区大小；wrapper 模板持有这些固定大小的空间，模型单步因此无需堆分配，批处理工作线程也各有一份独立空间。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | CasADi 后端的已编译模型。 |
| <code>spec</code> | <code>NativeCodegenSpec</code> | <code>—</code> | native 构建配置，提供批大小、线程、构建类型与报告详细程度。 |
| <code>output_dir</code> | <code>Path</code> | <code>—</code> | 生成源码的落地目录，不存在时创建。 |
| <code>module_name</code> | <code>str \| None</code> | <code>None</code> | 扩展模块名，默认 <code>None</code> 表示按模型 routing 的内容摘要 生成 <code>_fly_ruler_native_</code> 加 8 位十六进制。 |
| <code>reporter</code> | <code>_CompilationReporter \| None</code> | <code>None</code> | 编译报告器，默认 <code>None</code> 表示按 <code>spec</code> 新建一个。 |

**返回**

| 类型              | 说明                                     |
| ----------------- | ---------------------------------------- |
| <code>Path</code> | 生成源码所在的 <code>output_dir</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/native.py:64`

<a id="codegen_native"></a>

### `codegen_native`

```python
def codegen_native(model: CompiledModel[CasadiArray], spec: NativeCodegenSpec) -> CompiledModel[NativeArray]
```

把 CasADi 模型编译或恢复成 pybind11 扩展。

缓存查找刻意放在 `load_or_create_casadi_functions` 与 `ca.CodeGenerator` 之前。热路径只读取后端 manifest 与共享库，GTM 这类大模型不必重建符号图与 C 源码。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | CasADi 后端的已编译模型。 |
| <code>spec</code> | <code>NativeCodegenSpec</code> | <code>—</code> | native 构建配置，决定 ABI、缓存策略与报告详细程度。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>CompiledModel[NativeArray]</code> | NumPy 后端的已编译模型，其可调用对象由扩展模块实现。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 缓存策略要求持久化，但模型没有 CasADi 后端 artifact。 |
| <code>FileNotFoundError</code> | <code>"readonly"</code> 策略下缓存未命中。 |
| <code>RuntimeError</code> | CMake 构建失败，源码与日志已移入 failed 目录。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/native.py:301`
