"""通过 native NumPy 代码执行 CasADi 模型的环境。"""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import (
    BatchModel,
    CasadiModel,
    Compiler,
    NativeModel,
    NumpyArray,
)
from fly_ruler_core.targets import NativeBatchTarget, NativeTarget

from .base import FlyRulerEnv, FlyRulerVectorizedEnv, batch_runtime, scalar_runtime


class CasADiEnv(FlyRulerEnv[NumpyArray]):
    """将 CasADi 模型转换为 native NumPy 单环境执行。"""

    def __init__(
        self,
        model: CasadiModel,
        target: NativeTarget | None = None,
        compiler: Compiler | None = None,
    ):
        """转换 CasADi 模型并创建 native 环境。

        Args:
            model: 以 CasADi backend 编译的模型。
            target: 可选 native 编译目标；省略时使用默认 `NativeTarget()`。
            compiler: 可选转换编译器；省略时创建默认 `Compiler()`。

        Raises:
            TypeError: 模型 backend 不是 CasADi backend 时抛出。
            RuntimeError: native 构建失败时由 core 编译器抛出。
        """
        if model.backend is not fr.backends.casadi:
            raise TypeError(
                f"CasADiEnv requires casadi backend, got {model.backend.name}"
            )
        native_compiler = Compiler() if compiler is None else compiler
        native_target = NativeTarget() if target is None else target
        native_model: NativeModel = native_compiler.convert(model, target=native_target)
        runtime = scalar_runtime(
            native_model,
            lambda value: np.asarray(value, dtype=np.float64),
            owner=native_model._runtime_owner,
        )
        super().__init__(runtime, array_type=np.ndarray)


class CasADiVectorizedEnv(FlyRulerVectorizedEnv[NumpyArray]):
    """将 CasADi 模型转换为 native batch NumPy 向量环境。"""

    def __init__(
        self,
        model: CasadiModel,
        num_envs: int,
        target: NativeBatchTarget | None = None,
        compiler: Compiler | None = None,
    ):
        """转换 CasADi 模型并创建固定批次的 native 环境。

        Args:
            model: 以 CasADi backend 编译的模型。
            num_envs: 批量环境数；B=1 仍使用 `(1, n)` 输入/状态布局。
            target: 可选 native batch 目标，批次大小须与 `num_envs` 相等；
                省略时创建对应大小的 `NativeBatchTarget`。
            compiler: 可选转换编译器；省略时创建默认 `Compiler()`。

        Raises:
            TypeError: 模型 backend 不是 CasADi backend 时抛出。
            ValueError: 目标批次与 `num_envs` 不一致时抛出。
            RuntimeError: native batch 构建失败时由 core 编译器抛出。
        """
        if model.backend is not fr.backends.casadi:
            raise TypeError(
                f"CasADiVectorizedEnv requires casadi backend, got {model.backend.name}"
            )
        native_target = (
            NativeBatchTarget(batch_size=num_envs) if target is None else target
        )
        if native_target.batch_size != num_envs:
            raise ValueError(
                f"target batch size {native_target.batch_size} does not match "
                f"num_envs {num_envs}"
            )
        native_compiler = Compiler() if compiler is None else compiler
        native_model: BatchModel[NumpyArray] = native_compiler.convert(
            model, target=native_target
        )
        super().__init__(
            batch_runtime(
                native_model,
                lambda value: np.asarray(value, dtype=np.float64),
            ),
            num_envs=num_envs,
            array_type=np.ndarray,
        )
