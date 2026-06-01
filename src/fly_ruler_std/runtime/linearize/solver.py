"""线性化求解器核心逻辑。

在指定操作点处对 CasADi 编译模型求 Jacobian，
得到线性状态空间 (A, B, C, D)，并支持状态变换。
"""

from __future__ import annotations

from typing import Any

import casadi as ca
import numpy as np
from fly_ruler_core import CompiledModel

from fly_ruler_std.backends.casadi_backend import CasADiBackend
from fly_ruler_std.runtime.trim.solver import _build_slices
from fly_ruler_std.runtime.variables import (
    expand_key_list,
    expand_mapping,
    expand_pair_mapping,
)

from .result import LinearizationResult
from .spec import LinearizationSpec


class LinearizationSolver:
    """
    线性化求解器。

    在操作点处计算 Jacobian 得到 (A, B, C, D)。
    可选后处理相似变换实现状态替换。
    """

    def __init__(self, model: CompiledModel[ca.SX], spec: LinearizationSpec):
        self.model = model
        self.spec = spec
        self.backend = model.backend

        if not issubclass(self.backend, CasADiBackend):
            raise TypeError(
                "LinearizationSolver requires CasADiBackend, "
                f"got {self.backend.__name__}"
            )

        self._normalize_spec_keys()
        self._validate_keys()
        self._resolve_keys_and_sizes()

    # ---- validation --------------------------------------------------

    def _normalize_spec_keys(self) -> None:
        self.spec.x_op = expand_mapping(self.model.x, self.spec.x_op)
        self.spec.u_op = expand_mapping(self.model.u, self.spec.u_op)
        self.spec.p_override = expand_mapping(self.model.p, self.spec.p_override)
        self.spec.x_keys = expand_key_list(self.model.x, self.spec.x_keys)
        self.spec.u_keys = expand_key_list(self.model.u, self.spec.u_keys)
        self.spec.y_keys = expand_key_list(self.model.y, self.spec.y_keys)
        self.spec.state_mapping = expand_pair_mapping(
            self.model.x,
            self.model.y,
            self.spec.state_mapping,
        )

    def _validate_keys(self) -> None:
        valid_x = set(self.model.x_keys)
        valid_u = set(self.model.u_keys)
        valid_y = set(self.model.y_keys)
        valid_p = set(self.model.p_keys)

        for k in self.spec.x_op:
            if k not in valid_x:
                raise KeyError(f"x_op key {k!r} not in model.x_keys")
        for k in self.spec.u_op:
            if k not in valid_u:
                raise KeyError(f"u_op key {k!r} not in model.u_keys")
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
                raise KeyError(f"p_override key {k!r} not in model.p_keys")
        for xk, yk in self.spec.state_mapping.items():
            if xk not in valid_x:
                raise KeyError(f"state_mapping key {xk!r} not in model.x_keys")
            if yk not in valid_y:
                raise KeyError(f"state_mapping value {yk!r} not in model.y_keys")

    # ---- key/slice resolution ----------------------------------------

    def _compute_sizes(self, category: str) -> dict[str, int]:
        """Compute flat-vector sizes for each key."""
        plan_attr = {
            "x": "continuous_states_plan",
            "xdot": "continuous_tangents_plan",
            "u": "inputs_plan",
            "y": "outputs_plan",
            "p": "parameters_plan",
            "xd": "discrete_states_plan",
        }
        plan = getattr(self.model.execution_plan, plan_attr[category])
        return {key: size for _, size, _, key in plan}

    def _resolve_keys_and_sizes(self) -> None:
        self.x_keys = list(self.spec.x_keys if self.spec.x_keys else self.model.x_keys)
        self.u_keys = list(self.spec.u_keys if self.spec.u_keys else self.model.u_keys)
        self.y_keys = list(self.spec.y_keys if self.spec.y_keys else self.model.y_keys)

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

    # ---- solve -------------------------------------------------------

    def solve(self) -> LinearizationResult:
        # 1. build operating-point vectors
        x_op_flat = self._build_op_vec(self.model.x_keys, self._x_sizes, self.spec.x_op)
        u_op_flat = self._build_op_vec(self.model.u_keys, self._u_sizes, self.spec.u_op)
        # T = 0 for steady-state linearization
        n_xd = self.model.layout.discrete_states.total_size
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
        x_dot_vec = ca.vec(x_dot_raw)
        y_vec = ca.vec(y_raw)

        # 4. slice to selected variables
        x_slices = _build_slices(self.model.x_keys, self._x_sizes)
        xdot_slices = _build_slices(self.model.xdot_keys, self._xdot_sizes)
        u_slices = _build_slices(self.model.u_keys, self._u_sizes)
        y_slices = _build_slices(self.model.y_keys, self._y_sizes)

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
        A0_num, B0_num, C0_num, D0_num = jac_fn(x_op_flat, u_op_flat)  # type: ignore
        A0_num = np.array(A0_num)
        B0_num = np.array(B0_num)
        C0_num = np.array(C0_num)
        D0_num = np.array(D0_num)

        # 6. evaluate operating-point outputs using a CasADi Function
        eval_fn = ca.Function("eval_op", [x_sym, u_sym], [x_dot_sub, y_sub])
        x_dot_op_full, y_op_full = eval_fn(x_op_flat, u_op_flat)  # type: ignore
        x_dot_op = np.array(x_dot_op_full).flatten()
        y_op_val = np.array(y_op_full).flatten()

        # 7. state-mapping similarity transform
        A_num = A0_num
        B_num = B0_num
        C_num = C0_num
        D_num = D0_num
        T_mat: np.ndarray | None = None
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

    # ---- helpers -----------------------------------------------------

    def _build_op_vec(
        self,
        all_keys: list[str],
        sizes: dict[str, int],
        user_vals: dict[str, float | list[float]],
    ) -> np.ndarray:
        total = sum(sizes.values())
        vec = np.zeros(total)
        slices = _build_slices(all_keys, sizes)
        for key, val in user_vals.items():
            slc = slices[key]
            if isinstance(val, (int, float)):
                vec[slc.start] = float(val)
            else:
                arr = np.atleast_1d(np.asarray(val, dtype=float))
                # CasADi uses column-major for reshape; ravel('F') matches
                flat = arr.ravel(order="F") if arr.ndim == 2 else arr.ravel()
                n = slc.stop - slc.start
                vec[slc.start : slc.stop] = flat[:n]
        return vec

    def _build_param_vec(self) -> np.ndarray:
        """Build parameter vector from model defaults plus user overrides."""
        overrides: dict[Any, Any] = {
            key: np.asarray(value, dtype=float)
            for key, value in self.spec.p_override.items()
        }
        return np.asarray(self.model.p.build(overrides), dtype=float)

    @staticmethod
    def _slice_symbol(sym: ca.SX, slices: dict[str, slice], keys: list[str]) -> ca.SX:
        parts = [sym[int(slices[k].start) : int(slices[k].stop)] for k in keys]
        return ca.vertcat(*parts) if parts else ca.SX.zeros(0)  # type: ignore

    # ---- state mapping (similarity transform) ------------------------

    def _get_y_sym(self, x_sym: ca.SX) -> ca.SX:
        """Evaluate y = h(x, u_op) symbolically."""
        u_sym = ca.SX.sym("u", self.nu_full)  # type: ignore
        n_xd = int(self.model.layout.discrete_states.total_size)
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
        return ca.vec(y_raw)

    def _apply_state_mapping(
        self,
        A0: np.ndarray,
        B0: np.ndarray,
        C0: np.ndarray,
        D0: np.ndarray,
        x_op: np.ndarray,
        u_op: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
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
        x_slices = _build_slices(self.model.x_keys, self._x_sizes)
        y_slices = _build_slices(self.model.y_keys, self._y_sizes)
        x_full_sym = self._slice_symbol(x_sym, x_slices, self.x_keys)
        y_full = self._get_y_sym(x_full_sym)
        y_sel = self._slice_symbol(y_full, y_slices, self.y_keys)

        C_sub_func = ca.Function(
            "C_sub_jac",
            [x_sym, ca.SX()],
            [ca.jacobian(y_sel, x_sym)],
        )
        C_sub_mat = C_sub_func(x_op, u_op).full()  # type: ignore

        for new_row, (_, _, _, y_idx) in replaced_rows.items():
            T[new_row, :] = C_sub_mat[y_idx, :]

        # transform
        T_inv = np.linalg.inv(T)
        A = T @ A0 @ T_inv
        B = T @ B0
        C = C0 @ T_inv
        D = D0.copy()
        return A, B, C, D, T
