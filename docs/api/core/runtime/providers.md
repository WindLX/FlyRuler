# fly_ruler_core.runtime.providers

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

提供 NumPy、JAX 和 CasADi 的内置执行提供者。

## 公开成员

| 名称                | 类型 | 定义位置 |
| ------------------- | ---- | -------- |
| [`numpy`](#numpy)   | 属性 | 本页     |
| [`jax`](#jax)       | 属性 | 本页     |
| [`casadi`](#casadi) | 属性 | 本页     |

## 定义

<a id="numpy"></a>

### `numpy`

```python
numpy: BackendRuntime[NumpyArray] = BackendRuntime('numpy', _numpy_ops, bind_source)
```

绑定已保存 NumPy 目标的内置执行提供者。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/providers.py:50`

<a id="jax"></a>

### `jax`

```python
jax: BackendRuntime[JaxArray] = BackendRuntime('jax', _jax_ops, bind_source)
```

绑定已保存 JAX 目标的内置执行提供者。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/providers.py:52`

<a id="casadi"></a>

### `casadi`

```python
casadi: BackendRuntime[CasadiDMArray] = BackendRuntime('casadi', _casadi_ops, _bind_casadi)
```

绑定已保存 CasADi 目标的内置执行提供者。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/providers.py:54`
