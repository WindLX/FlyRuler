# fly_ruler_core.codegen.protocols

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

目标文件生成协议；不依赖编译器编排或执行提供者。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`BackendGenerator`](#backendgenerator) | 类   | 本页     |

## 定义

<a id="backendgenerator"></a>

### `BackendGenerator`

```python
class BackendGenerator(Protocol)
```

从模型事实生成尚未提交的文件草稿。

<a id="backendgenerator-emit"></a>

#### `emit`

```python
def emit(program: ModelProgram, stage: Path, *, options: CompileOptions) -> ArtifactDraft
```

在指定暂存目录中生成目标文件。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>program</code> | <code>ModelProgram</code> | <code>—</code> | 已准备的模型事实、program.resources及其统一只读资产。 |
| <code>stage</code> | <code>Path</code> | <code>—</code> | 由产物发布层提供的暂存目录。 |
| <code>options</code> | <code>CompileOptions</code> | <code>—</code> | 生成选项，包含依赖裁切策略。 |

**返回**

| 类型                       | 说明                                       |
| -------------------------- | ------------------------------------------ |
| <code>ArtifactDraft</code> | 文件角色、生成元数据和可选诊断组成的草稿。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/protocols.py:20`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/protocols.py:17`
