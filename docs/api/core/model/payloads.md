# fly_ruler_core.model.payloads

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

数值资产的声明入口、身份与存储策略。

默认值、资源准备和 FFI 数值操作数共用 PayloadRegistry。每个数组先保存快照和类型/shape/角色/内容身份，再按 PayloadPolicy 选择 inline 或 external 编码。小数组随引用保存数值，大数组在系统 artifact 发布时写入 assets.npz。

AssetManifest 从 Rust 计划选取引用，归档保留所有源资产；native 只派生活固定数组的布局，默认值继续初始化可变 p/x/xd。PAYLOADS 不维护平行的建模图。

## 公开成员

| 名称                                | 类型 | 定义位置 |
| ----------------------------------- | ---- | -------- |
| [`PayloadPolicy`](#payloadpolicy)   | 类   | 本页     |
| [`payload_policy`](#payload_policy) | 函数 | 本页     |

## 定义

<a id="payloadpolicy"></a>

### `PayloadPolicy`

```python
class PayloadPolicy(externalize_threshold: int = DEFAULT_EXTERNALIZE_THRESHOLD)
```

数值声明的存储策略；不改变数组角色或 native 资源绑定。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>externalize_threshold</code> | <code>int</code> | <code>DEFAULT_EXTERNALIZE_THRESHOLD</code> | 单个物理数组的元素数上限；严格超过才写 NPZ。 |

<a id="payloadpolicy-externalize_threshold"></a>

#### `externalize_threshold`

```python
externalize_threshold: int = DEFAULT_EXTERNALIZE_THRESHOLD
```

单数组元素数阈值，默认 1024；0 表示所有非空数值数组外置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/payloads.py:44`

<a id="payloadpolicy-__init__"></a>

#### `__init__`

```python
def __init__(externalize_threshold: int = DEFAULT_EXTERNALIZE_THRESHOLD) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/payloads.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/payloads.py:36`

<a id="payload_policy"></a>

### `payload_policy`

```python
def payload_policy(policy: PayloadPolicy) -> Generator[None]
```

在创建常量与构建模型的上下文中选择存储阈值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>policy</code> | <code>PayloadPolicy</code> | <code>—</code> | 不可变的存储策略；不改变资源数学语义。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Generator[None]</code> | 用于 <code>with</code> 的上下文管理器，退出时恢复外层策略。 |

**生成**

| 类型 | 说明 |
| --- | --- |
| <code>Generator[None]</code> | 无返回值；在上下文内调用原有数值声明和 <code>System.build</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/payloads.py:62`
