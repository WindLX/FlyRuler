# fly_ruler_core.backends

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

编译器与编译模型使用的公开后端对象。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`Backend`](backend_spec.md#backend) | 类 | [fly_ruler_core.backend_spec](backend_spec.md) |
| [`RuntimeOps`](backend_spec.md#runtimeops) | 类 | [fly_ruler_core.backend_spec](backend_spec.md) |
| [`casadi`](#casadi) | 属性 | 本页 |
| [`jax`](#jax) | 属性 | 本页 |
| [`numpy`](#numpy) | 属性 | 本页 |
| [`torch`](#torch) | 属性 | 本页 |

## 定义

<a id="casadi"></a>

### `casadi`

```python
casadi: Backend[CasadiDMArray] = Backend('casadi', _casadi_codegen, _casadi_runtime)
```

CasADi 后端；未安装 casadi 时为提示安装的占位对象。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:76`

<a id="jax"></a>

### `jax`

```python
jax: Backend[JaxArray] = Backend('jax', _jax_codegen, _jax_runtime)
```

JAX 后端；未安装 jax 时为提示安装的占位对象。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:73`

<a id="numpy"></a>

### `numpy`

```python
numpy: Backend[NumpyArray] = Backend('numpy', _numpy_codegen, _numpy_runtime)
```

始终可用的 NumPy 后端。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:70`

<a id="torch"></a>

### `torch`

```python
torch: Backend[TorchArray] = Backend('torch', _torch_codegen, _torch_runtime, options={'device': 'cpu', 'dtype': 'float32'})
```

可选 PyTorch 后端，默认使用 CPU、float32。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:105`
