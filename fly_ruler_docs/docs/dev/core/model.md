# 拓扑模型

`model` 模块定义 FlyRuler 的核心数据结构：System、Block、Port 和 Topology。它们是 Rust 内核分析、编译和执行的唯一权威来源。对于普通用户而言，这些结构通过 `PyIrBuilder` 间接创建，不直接操作 `Topology`。

## 用户可见的入口：PyIrBuilder

`PyIrBuilder` 是 Python 声明层与 Rust 内核之间的 authoring-time 对象。

- `@fr.block` 和 `@fr.system` 函数体中的所有声明（`fr.input`、`fr.state`、`fr.connect` 等）都写入当前线程的 `PyIrBuilder`。
- 用户拿到的是 `BlockHandle` / `SubsystemHandle` / `Signal` 等路径化对象，不是内部 Rust ID。
- `PyIrBuilder` 最终通过 `PyCompiler.compile_from_builder()` 进入 Rust 7 步编译管线。

## 核心实体

### `SystemDefinition` / `BlockDefinition`

`@fr.system` 和 `@fr.block` 返回的装饰器包装对象。调用它们会触发一次声明执行，生成新的作用域并写入 `PyIrBuilder`。

### `BlockHandle` / `SubsystemHandle`

Python 侧拿到的句柄，携带 `path` 字段（例如 `"Root.plant"`、`"Root.ctrl.gain"`）。用于连接和引用端口：

```python
gain = Gain(name="gain")
ctrl >> gain.u      # 或 fr.connect(ctrl, gain.u)
```

### `Signal`（`PySignal`）

路径化的信号对象，支持重载的代数运算：

```python
y = 2.0 * u + bias
```

每个 `Signal` 携带：名称、路径、维度、数据类型、单位、描述，以及可选的流形语义（`Euclidean` 或 `SO3`）。SO3 state 还由 shape 唯一确定 `Quaternion` 或 `RotationMatrix` representation：`(4,)` 是 scalar-first quaternion，`(3,3)` 是 row-major rotation matrix；`(9,)` 及其它 shape 会得到结构化 diagnostic。representation 会进入 System JSON、变量布局与生成的 layout Markdown。

### `PortKind`

端口统一表示七种接口：

| `PortKind`      | 含义         | 伴随物       |
| --------------- | ------------ | ------------ |
| `Input`         | 输入端口     | —            |
| `Output`        | 输出端口     | —            |
| `State`         | 连续状态     | 伴随导数端口 |
| `DiscreteState` | 离散状态     | 伴随更新端口 |
| `Parameter`     | 参数         | 默认值       |
| `SystemInput`   | 系统输入端口 | —            |
| `SystemOutput`  | 系统输出端口 | —            |

每个 Port 携带：名称、维度（`Dimension`）、数据类型（`DType`）、所有者、描述和单位。

### `Topology`

Rust 内部协调器，维护 system / block / port 三个 slot map 以及连接关系。Python 用户不直接构造 `Topology`，它由 Rust `materialize` 步骤从 `SystemIr` 生成。

## 作用域规则

- **Block 作用域**：可调用 `fr.input`、`fr.state`、`fr.dstate`、`fr.param`、`fr.output`、 `fr.dynamics`、`fr.next_step`、`fr.constrain`、`fr.effects`。
- **System 作用域**：可调用 `fr.input`、`fr.export`、`fr.effects`、`fr.jacobian`、`fr.connect`、`>>`；System effects 和 Jacobian 会 materialize 为具有显式依赖的 synthetic Block。
- **嵌套子系统**：`@fr.system` 在另一个 system 中实例化时形成 subsystem；内部 builder 负责作用域进入和退出。

## 连接规则

1. 一个输入端口只能连接一个输出端口（多对一）。
2. 两端数据类型相同。
3. 两端维度兼容。
4. 输出不能连输出，输入不能连输入。

推荐使用操作符语法：

```python
src >> dst
```

等效于：

```python
fr.connect(src, dst)
```

## 路径作为稳定标识

所有运行时暴露的类型都使用**路径字符串**作为稳定标识，例如：

```text
Root.plant::force_body
Root.ctrl.gain::y
```

Rust 内部 `SystemId` / `BlockId` / `PortId` 从不跨越 FFI 边界。这一设计保证了编译产物在不同运行、不同进程间可复用，也使得 codegen 缓存和 Parquet 列名稳定。

## 相关页面

- [内核概览](/dev/core/)
- [分析管线](/dev/core/analysis)
- [Python 绑定](/dev/core/ffi)
