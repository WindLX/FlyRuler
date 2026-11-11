# fly_ruler_core.compiler

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

准备模型程序并生成确定目标的文件闭包。

## 公开成员

| 名称                  | 类型 | 定义位置 |
| --------------------- | ---- | -------- |
| [`prepare`](#prepare) | 函数 | 本页     |
| [`compile`](#compile) | 函数 | 本页     |

## 定义

<a id="prepare"></a>

### `prepare`

```python
def prepare(definition: PyIrBuilder, *, settings: ModelSettings | None = None, context: OperationContext | None = None) -> ModelProgram
```

将已封口声明准备为后端无关模型程序。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>definition</code> | <code>PyIrBuilder</code> | <code>—</code> | SystemDefinition.build返回的已封口IR。 |
| <code>settings</code> | <code>ModelSettings \| None</code> | <code>None</code> | 模型数值语义，省略使用ModelSettings默认值。 |
| <code>context</code> | <code>OperationContext \| None</code> | <code>None</code> | 本次准备的存储与缓存策略，省略使用临时工作目录。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>ModelProgram</code> | 包含现有Rust计划、拓扑、资源引用与数值设置的ModelProgram。 |

**异常**

| 类型                           | 说明                   |
| ------------------------------ | ---------------------- |
| <code>ValueError</code>        | 模型存在编译诊断错误。 |
| <code>FileNotFoundError</code> | 只读缓存缺少所需计划。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/__init__.py:30`

<a id="compile"></a>

### `compile`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>compile(program: ModelProgram, *, target=targets.numpy, options: CompileOptions \| None = None, context: OperationContext \| None = None)</code> | <code>TargetProgram[RuntimeInstance[NumpyArray]]</code> |
| <code>compile(program: ModelProgram, *, target=targets.jax, options: CompileOptions \| None = None, context: OperationContext \| None = None)</code> | <code>TargetProgram[RuntimeInstance[JaxArray]]</code> |
| <code>compile(program: ModelProgram, *, target=targets.casadi, options: CompileOptions \| None = None, context: OperationContext \| None = None)</code> | <code>TargetProgram[CasadiModel]</code> |
| <code>compile(program: ModelProgram, *, target: PythonTarget[ArrayT], options: CompileOptions \| None = None, context: OperationContext \| None = None)</code> | <code>TargetProgram[RuntimeInstance[ArrayT]]</code> |
| <code>compile(program: ModelProgram, *, target: NativeTarget, options: CompileOptions \| None = None, context: OperationContext \| None = None)</code> | <code>TargetProgram[NativeModel]</code> |
| <code>compile(program: ModelProgram, *, target: NativeBatchTarget, options: CompileOptions \| None = None, context: OperationContext \| None = None)</code> | <code>TargetProgram[BatchModel[NumpyArray]]</code> |

生成目标文件闭包，运行函数通过runtime.bind显式绑定。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>program</code> | <code>ModelProgram</code> | <code>—</code> | prepare或artifacts.read_program产生的模型程序。 |
| <code>target</code> | <code>targets.numpy \| targets.jax \| targets.casadi \| None \| PythonTarget[ArrayT] \| NativeTarget \| NativeBatchTarget</code> | <code>见上方重载表</code> | 内置或显式目标；省略使用CasADi。 |
| <code>options</code> | <code>CompileOptions \| None</code> | <code>None</code> | 代码生成选择，不覆盖模型设置。 |
| <code>context</code> | <code>OperationContext \| None</code> | <code>None</code> | 存储、缓存与报告策略。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>TargetProgram[RuntimeInstance[NumpyArray]] \| TargetProgram[RuntimeInstance[JaxArray]] \| TargetProgram[CasadiModel] \| TargetProgram[RuntimeInstance[ArrayT]] \| TargetProgram[NativeModel] \| TargetProgram[BatchModel[NumpyArray]]</code> | 携带目标运行类型的TargetProgram；不包含已加载的运行函数。 |

**异常**

| 类型                           | 说明                             |
| ------------------------------ | -------------------------------- |
| <code>TypeError</code>         | 程序、选项或目标类型不受支持。   |
| <code>ValueError</code>        | 计划不满足目标能力或操作符要求。 |
| <code>FileNotFoundError</code> | 只读缓存没有所需生成阶段。       |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/__init__.py:108`
