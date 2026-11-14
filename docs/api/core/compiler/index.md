# fly_ruler_core.compiler

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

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
def prepare(definition: ModelDeclaration, *, settings: ModelSettings | None = None, context: OperationContext | None = None) -> ModelProgram
```

将封口声明准备为数值语义与资源完整的模型程序。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>definition</code> | <code>ModelDeclaration</code> | <code>—</code> | System.build 返回的独立声明。 |
| <code>settings</code> | <code>ModelSettings \| None</code> | <code>None</code> | 数值设置；省略使用默认值，积分方法在此解析为规范名称。 |
| <code>context</code> | <code>OperationContext \| None</code> | <code>None</code> | 本次准备的缓存与存储策略。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>ModelProgram</code> | 拥有计划、规范布局、资源数学结果和完整身份的 ModelProgram。 |

**异常**

| 类型                           | 说明                               |
| ------------------------------ | ---------------------------------- |
| <code>TypeError</code>         | 声明或设置的类型不受支持。         |
| <code>ValueError</code>        | 模型检查、积分方法或资源准备失败。 |
| <code>FileNotFoundError</code> | 只读准备缓存未命中。               |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/_prepare/__init__.py:18`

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

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | 程序、选项或目标类型不受支持。 |
| <code>ValueError</code> | 计划不满足目标能力/操作符要求，或CMake参数非法、覆盖库自有配置。 |
| <code>FileNotFoundError</code> | 只读缓存没有所需生成阶段，或显式CMake脚本不存在。 |
| <code>RuntimeError</code> | 找不到CMake或构建没有交付有效模块。 |
| <code>subprocess.CalledProcessError</code> | 工具链探测、CMake配置或构建失败。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/__init__.py:84`
