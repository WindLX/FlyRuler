"""线性化求解器核心逻辑。

在指定操作点处对 CasADi 编译模型求 Jacobian，
得到线性状态空间 (A, B, C, D)，并支持状态变换。
"""

from __future__ import annotations

from typing import Any, cast

import casadi as ca
import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import CompiledModel, NumpyArray
from fly_ruler_core.runtime.backend import CasadiArray

from fly_ruler_std.runtime.trim.solver import _build_slices

from .result import LinearizationResult
from .spec import LinearizationSpec


class LinearizationSolver:
    """在操作点求 Jacobian 得到线性状态空间模型的求解器。

    支持按 `x_keys`、`u_keys`、`y_keys` 选取变量子集，并可通过状态映射做相似
    变换。

    Examples:
        ```python
        solver = LinearizationSolver(compiled_model, linearize_spec)
        result = solver.solve()
        ```
    """

    def __init__(self, model: CompiledModel[CasadiArray], spec: LinearizationSpec):
        """保存模型与规格并校验后端、键名与变量尺寸。

        Args:
            model: 以 `fr.backends.casadi` 后端编译的模型。
            spec: 线性化规格，定义操作点、变量子集与可选状态映射。

        Raises:
            TypeError: 模型不是用 CasADi 后端编译的。
            KeyError: 规格中的键不在模型对应的变量键集合中。
        """
        self.model = model
        """以 CasADi 后端编译的模型。"""
        self.spec = spec
        """线性化规格。"""

        self._validate_casadi_backend()
        self._validate_keys()
        self._resolve_keys_and_sizes()

    def _validate_casadi_backend(self) -> None:
        """确认模型由 CasADi 代码生成后端编译。"""
        if (
            self.model.backend is not fr.backends.casadi
            and self.model.backend.name != "casadi"
        ):
            raise TypeError(
                "LinearizationSolver requires a model compiled with "
                "CompilerSpec(backend=fr.backends.casadi)."
            )

    def _validate_keys(self) -> None:
        valid_x = set(self.model.x.keys)
        valid_u = set(self.model.u.keys)
        valid_y = set(self.model.y.keys)
        valid_p = set(self.model.p.keys)

        for k in self.spec.x_op:
            if k not in valid_x:
                raise KeyError(f"x_op key {k!r} not in model.x.keys")
        for k in self.spec.u_op:
            if k not in valid_u:
                raise KeyError(f"u_op key {k!r} not in model.u.keys")
        for klist, domain, name in [
            (self.spec.x_keys, valid_x, "x_keys"),
            (self.spec.u_keys, valid_u, "u_keys"),
            (self.spec.y_keys, valid_y, "y_keys"),
        ]:
            if klist:
                for k in klist:
                    if k not in domain:
                        raise KeyError(f"{name} {k!r} not in model.{name}")
        for k in self.spec.p_override:
            if k not in valid_p:
                raise KeyError(f"p_override key {k!r} not in model.p.keys")
        for xk, yk in self.spec.state_mapping.items():
            if xk not in valid_x:
                raise KeyError(f"state_mapping key {xk!r} not in model.x.keys")
            if yk not in valid_y:
                raise KeyError(f"state_mapping value {yk!r} not in model.y.keys")

    def _compute_sizes(self, category: str) -> dict[str, int]:
        """按类别统计各键在扁平向量里的长度。"""
        if category == "x":
            plan = self.model.plan.continuous_states_plan
        elif category == "xdot":
            plan = self.model.plan.continuous_tangents_plan
        elif category == "u":
            plan = self.model.plan.inputs_plan
        elif category == "y":
            plan = self.model.plan.outputs_plan
        elif category == "p":
            plan = self.model.plan.parameters_plan
        elif category == "xd":
            plan = self.model.plan.discrete_states_plan
        else:
            raise ValueError(f"unknown variable category {category!r}")
        if plan is None:
            raise ValueError(f"compiled model has no {category!r} layout plan")
        return {key: size for _, size, _, key in plan}

    def _resolve_keys_and_sizes(self) -> None:
        self.x_keys = list(self.spec.x_keys if self.spec.x_keys else self.model.x.keys)
        self.u_keys = list(self.spec.u_keys if self.spec.u_keys else self.model.u.keys)
        self.y_keys = list(self.spec.y_keys if self.spec.y_keys else self.model.y.keys)

        self._x_sizes = self._compute_sizes("x")
        self._xdot_sizes = self._compute_sizes("xdot")
        self._u_sizes = self._compute_sizes("u")
        self._y_sizes = self._compute_sizes("y")
        self._p_sizes = self._compute_sizes("p")

        self.nx = sum(self._x_sizes[k] for k in self.x_keys)
        self.nu = sum(self._u_sizes[k] for k in self.u_keys)
        self.ny = sum(self._y_sizes[k] for k in self.y_keys)
        self.nx_full = sum(self._x_sizes.values())
        self.nu_full = sum(self._u_sizes.values())

    def solve(self) -> LinearizationResult:
        """在当前操作点线性化模型得到状态空间矩阵。

        计算动态与输出对状态、输入的 Jacobian 得到 A、B、C、D，并按需应用状态
        映射的相似变换。

        Returns:
            线性化结果，含操作点状态、输入、输出、状态导数、A、B、C、D 与元数据。

        Raises:
            ValueError: 操作点处 A、B、C、D、输出或状态导数出现非有限值。
        """
        # 1. build operating-point vectors
        x_op_flat = self._build_op_vec(self.model.x.keys, self._x_sizes, self.spec.x_op)
        u_op_flat = self._build_op_vec(self.model.u.keys, self._u_sizes, self.spec.u_op)
        # T = 0 for steady-state linearization
        n_xd = (
            self.model.plan.layout.discrete_states.total_size
            if self.model.plan.layout
            else 0
        )
        t_sym = ca.SX.zeros(1)  # type: ignore
        xd_fixed_sym = ca.SX.zeros(n_xd)  # type: ignore
        p_flat = self._build_param_vec()

        # 2. build symbolic variables
        x_sym = ca.SX.sym("x", self.nx_full)  # type: ignore
        u_sym = ca.SX.sym("u", self.nu_full)  # type: ignore

        # 3. call continuous_fn to get symbolic expressions
        x_dot_raw, _, y_raw, _ = self.model.continuous_fn(
            t_sym,
            x_sym,
            xd_fixed_sym,
            u_sym,
            p_flat,  # type: ignore
        )
        x_dot_vec = ca.vec(cast(ca.SX, x_dot_raw))
        y_vec = ca.vec(cast(ca.SX, y_raw))

        # 4. slice to selected variables
        x_slices = _build_slices(self.model.x.keys, self._x_sizes)
        xdot_slices = _build_slices(self.model.xdot.keys, self._xdot_sizes)
        u_slices = _build_slices(self.model.u.keys, self._u_sizes)
        y_slices = _build_slices(self.model.y.keys, self._y_sizes)

        x_sub = self._slice_symbol(x_sym, x_slices, self.x_keys)
        u_sub = self._slice_symbol(u_sym, u_slices, self.u_keys)
        x_dot_sub = self._slice_symbol(x_dot_vec, xdot_slices, self.x_keys)
        y_sub = self._slice_symbol(y_vec, y_slices, self.y_keys)

        # 5. compute Jacobians via CasADi function
        J_A = ca.jacobian(x_dot_sub, x_sub)
        J_B = ca.jacobian(x_dot_sub, u_sub)
        J_C = ca.jacobian(y_sub, x_sub)
        J_D = ca.jacobian(y_sub, u_sub)

        jac_fn = ca.Function("jac_all", [x_sym, u_sym], [J_A, J_B, J_C, J_D])
        A0_raw, B0_raw, C0_raw, D0_raw = jac_fn(x_op_flat, u_op_flat)  # type: ignore
        A0_num = self.model.to_numpy(A0_raw)
        B0_num = self.model.to_numpy(B0_raw)
        C0_num = self.model.to_numpy(C0_raw)
        D0_num = self.model.to_numpy(D0_raw)

        # 6. evaluate operating-point outputs using a CasADi Function
        eval_fn = ca.Function("eval_op", [x_sym, u_sym], [x_dot_sub, y_sub])
        x_dot_op_full, y_op_full = eval_fn(x_op_flat, u_op_flat)  # type: ignore
        x_dot_op = self.model.to_numpy(x_dot_op_full).reshape(-1)
        y_op_val = self.model.to_numpy(y_op_full).reshape(-1)

        x_components = [key for key in self.x_keys for _ in range(self._x_sizes[key])]
        u_components = [key for key in self.u_keys for _ in range(self._u_sizes[key])]
        y_components = [key for key in self.y_keys for _ in range(self._y_sizes[key])]
        issues: list[str] = []
        for name, matrix, rows, columns in (
            ("A", A0_num, x_components, x_components),
            ("B", B0_num, x_components, u_components),
            ("C", C0_num, y_components, x_components),
            ("D", D0_num, y_components, u_components),
        ):
            for row, column in np.argwhere(~np.isfinite(matrix))[:8]:
                issues.append(f"{name}[{rows[row]} <- {columns[column]}]")
        for name, values, paths in (
            ("xdot", x_dot_op, x_components),
            ("y", y_op_val, y_components),
        ):
            for index in np.flatnonzero(~np.isfinite(values))[:8]:
                issues.append(f"{name}[{paths[index]}]")
        if issues:
            raise ValueError(
                "linearization produced non-finite values at the operating point: "
                + ", ".join(issues)
            )

        # 7. state-mapping similarity transform
        A_num = A0_num
        B_num = B0_num
        C_num = C0_num
        D_num = D0_num
        T_mat: NumpyArray | None = None
        used_transform = False

        if self.spec.state_mapping:
            A_num, B_num, C_num, D_num, T_mat = self._apply_state_mapping(
                A0_num,
                B0_num,
                C0_num,
                D0_num,
                x_op_flat,
                u_op_flat,
            )
            used_transform = True

        return LinearizationResult(
            success=True,
            x_op=x_op_flat,
            u_op=u_op_flat,
            y_op=y_op_val,
            x_dot_op=x_dot_op,
            A=A_num,
            B=B_num,
            C=C_num,
            D=D_num,
            x_keys=self.x_keys,
            u_keys=self.u_keys,
            y_keys=self.y_keys,
            dt=self.model.dt,
            use_state_transform=used_transform,
            T=T_mat,
            state_mapping=(self.spec.state_mapping if used_transform else None),
        )

    def _build_op_vec(
        self,
        all_keys: list[str],
        sizes: dict[str, int],
        user_vals: dict[str, float | list[float]],
    ) -> NumpyArray:
        total = sum(sizes.values())
        vec = np.zeros(total)
        slices = _build_slices(all_keys, sizes)
        for key, val in user_vals.items():
            slc = slices[key]
            if isinstance(val, (int, float)):
                vec[slc.start] = float(val)
            else:
                arr = np.asarray(val, dtype=float).reshape(-1)
                # CasADi uses column-major for reshape; ravel('F') matches
                flat = arr.ravel(order="F") if arr.ndim == 2 else arr.ravel()
                n = slc.stop - slc.start
                vec[slc.start : slc.stop] = flat[:n]
        return vec

    def _build_param_vec(self) -> NumpyArray:
        """用模型默认值与用户覆盖拼出参数向量。"""
        overrides: dict[Any, Any] = {
            key: np.asarray(value, dtype=float)
            for key, value in self.spec.p_override.items()
        }
        return self.model.to_numpy(self.model.p.build(overrides)).reshape(-1)

    @staticmethod
    def _slice_symbol(sym: ca.SX, slices: dict[str, slice], keys: list[str]) -> ca.SX:
        parts = [sym[int(slices[k].start) : int(slices[k].stop)] for k in keys]
        return cast(ca.SX, ca.vertcat(*parts)) if parts else cast(ca.SX, ca.SX.zeros(0))

    def _get_y_sym(self, x_sym: ca.SX) -> ca.SX:
        """符号化求值 y = h(x, u_op)。"""
        u_sym = ca.SX.sym("u", self.nu_full)  # type: ignore
        n_xd = (
            self.model.plan.layout.discrete_states.total_size
            if self.model.plan.layout
            else 0
        )
        t_sym = ca.SX.zeros(1)  # type: ignore
        xd_fixed_sym = ca.SX.zeros(n_xd)  # type: ignore
        p_flat = self._build_param_vec()
        _, _, y_raw, _ = self.model.continuous_fn(
            t_sym,
            x_sym,
            xd_fixed_sym,
            u_sym,
            p_flat,  # type: ignore
        )
        return ca.vec(cast(ca.SX, y_raw))

    def _apply_state_mapping(
        self,
        A0: NumpyArray,
        B0: NumpyArray,
        C0: NumpyArray,
        D0: NumpyArray,
        x_op: NumpyArray,
        u_op: NumpyArray,
    ) -> tuple[NumpyArray, NumpyArray, NumpyArray, NumpyArray, NumpyArray]:
        """后处理相似变换：用选定的 y 替换指定 x。"""
        nx = self.nx
        mapping = self.spec.state_mapping  # {x_key: y_key}

        # build index maps
        x_key_to_start = {}
        pos = 0
        for k in self.x_keys:
            x_key_to_start[k] = pos
            pos += self._x_sizes[k]

        y_key_to_start = {}
        pos = 0
        for k in self.y_keys:
            y_key_to_start[k] = pos
            pos += self._y_sizes[k]

        # identify replaced / kept indices
        replaced_rows: dict[int, tuple[str, str, int, int]] = {}
        for x_key, y_key in mapping.items():
            x_start = x_key_to_start[x_key]
            x_size = self._x_sizes[x_key]
            y_start = y_key_to_start[y_key]
            y_size = self._y_sizes[y_key]
            if x_size != y_size:
                raise ValueError(
                    f"Dimension mismatch: {x_key} ({x_size}) vs {y_key} ({y_size})"
                )
            for offset in range(x_size):
                replaced_rows[x_start + offset] = (
                    x_key,
                    y_key,
                    x_start + offset,
                    y_start + offset,
                )

        kept_rows = [i for i in range(nx) if i not in replaced_rows]

        # build T: kept rows = unit, replaced rows = C_sub rows
        T = np.zeros((nx, nx))
        for i in kept_rows:
            T[i, i] = 1.0

        # compute C_sub = d(y_mapped)/d(x) numerically
        x_sym = ca.SX.sym("x", nx)  # type: ignore
        x_slices = _build_slices(self.model.x.keys, self._x_sizes)
        y_slices = _build_slices(self.model.y.keys, self._y_sizes)
        x_full_sym = self._slice_symbol(x_sym, x_slices, self.x_keys)
        y_full = self._get_y_sym(x_full_sym)
        y_sel = self._slice_symbol(y_full, y_slices, self.y_keys)

        C_sub_func = ca.Function(
            "C_sub_jac",
            [x_sym, ca.SX()],
            [ca.jacobian(y_sel, x_sym)],
        )
        C_sub_mat = self.model.to_numpy(C_sub_func(x_op, u_op))  # type: ignore

        for new_row, (_, _, _, y_idx) in replaced_rows.items():
            T[new_row, :] = C_sub_mat[y_idx, :]

        # transform
        T_inv = np.linalg.inv(T)
        A = T @ A0 @ T_inv
        B = T @ B0
        C = C0 @ T_inv
        D = D0.copy()
        return A, B, C, D, T


__all__ = [
    "LinearizationSolver",
]
