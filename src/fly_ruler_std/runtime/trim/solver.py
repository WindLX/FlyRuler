"""配平求解器核心逻辑。

基于 CasADi 符号计算构建 NLP 问题，使用 IPOPT 等求解器寻找稳态配平点。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

import casadi as ca
import numpy as np
from fly_ruler_core import CompiledModel, VariableRef

from fly_ruler_std.runtime.variables import expand_mapping

from .result import TrimResult
from .spec import TrimSpec


class TrimSolver:
    """
    配平求解器。

    使用方法:
        solver = TrimSolver(compiled_model, trim_spec)
        result = solver.solve(verbose=True)

    注意: 模型必须使用 backend="casadi" 编译。
    """

    def __init__(self, model: CompiledModel[ca.SX], spec: TrimSpec):
        self.model = model
        self.spec = spec

        # 校验后端
        self._validate_casadi_backend()

        self._normalize_spec_keys()

        # 校验用户 key
        self._validate_keys()

        # 计算尺寸
        self._x_sizes = _compute_sizes(model, "x")
        self._xdot_sizes = _compute_sizes(model, "xdot")
        self._u_sizes = _compute_sizes(model, "u")
        self._y_sizes = _compute_sizes(model, "y")

        self._nx = sum(self._x_sizes.values())
        self._nu = sum(self._u_sizes.values())

    def _validate_casadi_backend(self) -> None:
        """Verify the model was compiled with CasADi codegen backend."""
        src = self.model.module.source_code
        if "casadi" not in src and "ca." not in src:
            raise TypeError(
                "TrimSolver requires a model compiled with "
                "CompilerSpec(backend='casadi')."
            )

    def _normalize_spec_keys(self) -> None:
        self.spec.state_value = expand_mapping(self.model.x, self.spec.state_value)
        self.spec.input_value = expand_mapping(self.model.u, self.spec.input_value)
        self.spec.output_value = expand_mapping(self.model.y, self.spec.output_value)
        self.spec.param_value = expand_mapping(self.model.p, self.spec.param_value)
        self.spec.state_derivative = expand_mapping(
            self.model.xdot, self.spec.state_derivative
        )
        self.spec.state_bounds = expand_mapping(self.model.x, self.spec.state_bounds)
        self.spec.input_bounds = expand_mapping(self.model.u, self.spec.input_bounds)
        self.spec.output_bounds = expand_mapping(self.model.y, self.spec.output_bounds)
        self.spec.initial_guess = {
            **expand_mapping(self.model.x, self.spec.initial_guess),
            **expand_mapping(self.model.u, self.spec.initial_guess),
        }

    def _validate_keys(self) -> None:
        valid_x = set(self.model.x_keys) | set(self.model.x.names())
        valid_u = set(self.model.u_keys) | set(self.model.u.names())
        valid_y = set(self.model.y_keys) | set(self.model.y.names())
        valid_p = set(self.model.p_keys) | set(self.model.p.names())

        for d in (
            self.spec.state_value,
            self.spec.state_bounds,
            self.spec.state_derivative,
        ):
            for key in d:
                if key not in valid_x:
                    raise KeyError(f"TrimSpec key '{key}' 不在 model x_keys 中。")

        for d in (self.spec.input_value, self.spec.input_bounds):
            for key in d:
                if key not in valid_u:
                    raise KeyError(f"TrimSpec key '{key}' 不在 model u_keys 中。")

        for d in (self.spec.output_value, self.spec.output_bounds):
            for key in d:
                if key not in valid_y:
                    raise KeyError(f"TrimSpec key '{key}' 不在 model y_keys 中。")

        for key in self.spec.param_value:
            if key not in valid_p:
                raise KeyError(f"TrimSpec key '{key}' 不在 model p_keys 中。")

    def solve(self, verbose: bool = False) -> TrimResult:
        # 1. 符号变量
        x_sym = ca.SX.sym("x", self._nx)  # type: ignore
        u_sym = ca.SX.sym("u", self._nu)  # type: ignore

        # 固定离散状态 & 参数
        t_sym = ca.SX.zeros(1)  # type: ignore
        n_xd = (
            self.model.plan.layout.discrete_states.total_size
            if self.model.plan.layout
            else 0
        )
        xd_fixed = ca.SX.zeros(n_xd)  # type: ignore
        p_values = cast(Mapping[str | VariableRef, Any], self.spec.param_value)
        p_fixed = self.model.p.build(p_values)

        # 2. 调用 continuous_fn → 符号表达式
        x_dot_raw, _, y_raw, _ = self.model.continuous_fn(
            t_sym,
            x_sym,
            xd_fixed,
            u_sym,
            p_fixed,
        )
        x_dot_vec = ca.vec(x_dot_raw)
        y_vec = ca.vec(y_raw)

        # 3. 切片映射
        x_slices = _build_slices(self.model.x_keys, self._x_sizes)
        xdot_slices = _build_slices(self.model.xdot_keys, self._xdot_sizes)
        u_slices = _build_slices(self.model.u_keys, self._u_sizes)
        y_slices = _build_slices(self.model.y_keys, self._y_sizes)

        def _get(flat: ca.SX, key: str) -> ca.SX:
            slc = (
                x_slices.get(key)
                or xdot_slices.get(key)
                or u_slices.get(key)
                or y_slices.get(key)
            )
            if slc is None:
                raise KeyError(f"Key '{key}' not found")
            return flat[slc.start : slc.stop]  # type: ignore[operator]

        # 4. 构建约束
        g: list[ca.SX] = []
        lbg: list[float] = []
        ubg: list[float] = []

        def _add_eq(sym_expr: ca.SX, target: float | np.ndarray) -> None:
            n = int(sym_expr.numel())
            target_vec = _constraint_vector(target, n, "equality target")
            expr = sym_expr - ca.DM(target_vec)
            g.append(expr)
            lbg.extend([0.0] * n)
            ubg.extend([0.0] * n)

        def _add_bound(
            sym_expr: ca.SX,
            lb: float | np.ndarray | None,
            ub: float | np.ndarray | None,
        ) -> None:
            g.append(sym_expr)
            n = int(sym_expr.numel())
            lbg.extend(_bound_vector(lb, n, -np.inf, "lower bound"))
            ubg.extend(_bound_vector(ub, n, np.inf, "upper bound"))

        for key, val in self.spec.state_value.items():
            if val is not None:
                _add_eq(_get(x_sym, key), val)

        for key, (lb, ub) in self.spec.state_bounds.items():
            _add_bound(_get(x_sym, key), lb, ub)

        for key, target in self.spec.state_derivative.items():
            slc = xdot_slices[key]
            _add_eq(x_dot_vec[slc.start : slc.stop], target)

        for key, val in self.spec.input_value.items():
            if val is not None:
                _add_eq(_get(u_sym, key), val)

        for key, (lb, ub) in self.spec.input_bounds.items():
            _add_bound(_get(u_sym, key), lb, ub)

        for key, val in self.spec.output_value.items():
            if val is not None:
                _add_eq(_get(y_vec, key), val)

        for key, (lb, ub) in self.spec.output_bounds.items():
            _add_bound(_get(y_vec, key), lb, ub)

        # 5. 目标: 最小化 u² + 未约束导数²
        w_u = self.spec.objective_weights["u"]
        w_xd = self.spec.objective_weights["x_dot"]
        obj = ca.SX(0)
        if self._nu > 0:
            obj += w_u * ca.dot(u_sym, u_sym)
        constrained_xd = set(self.spec.state_derivative.keys())
        for key in self.model.x_keys:
            if key not in constrained_xd:
                slc = x_dot_vec[xdot_slices[key].start : xdot_slices[key].stop]
                obj += w_xd * ca.dot(slc, slc)

        # 6. 初始猜测
        z0 = _build_z0(self._nx, self._nu, x_slices, u_slices, self.spec)

        # 7. NLP & 求解
        z_sym = ca.vertcat(x_sym, u_sym)
        g_vec = ca.vertcat(*g) if g else ca.SX.zeros(0)  # type: ignore

        opts = {
            "ipopt.print_level": 5 if verbose else 0,
            "ipopt.max_iter": 500,
            "ipopt.tol": 1e-4,
            "ipopt.constr_viol_tol": 1e-4,
            "ipopt.acceptable_tol": 1e-3,
            "ipopt.sb": "yes",
            "print_time": verbose,
        }
        opts.update(self.spec.solver_opts)

        solver = ca.nlpsol(
            "trim", self.spec.solver_name, {"x": z_sym, "f": obj, "g": g_vec}, opts
        )
        sol = solver(
            x0=z0, lbg=lbg if lbg else ca.DM([]), ubg=ubg if ubg else ca.DM([])
        )

        success = bool(solver.stats()["success"])
        stats = dict(solver.stats())

        z_opt = np.array(sol["x"]).flatten()
        x_opt = z_opt[: self._nx]
        u_opt = z_opt[self._nx :]

        # 数值评估 y 和 x_dot
        eval_fn = ca.Function(
            "eval",
            [x_sym, u_sym],
            [x_dot_vec, y_vec],
        )
        assert eval_fn is not None, "Failed to create evaluation function"
        assert eval_fn.n_in() == 2 and eval_fn.n_out() == 2, (
            "Unexpected eval_fn signature"
        )
        x_dot_val, y_val = eval_fn(x_opt, u_opt)  # type: ignore
        x_dot_val = np.array(x_dot_val).flatten()
        y_val = np.array(y_val).flatten()

        return TrimResult(
            success=success,
            x_opt=x_opt,
            u_opt=u_opt,
            y_opt=y_val,
            x_dot_opt=x_dot_val,
            stats=stats,
            x_keys=list(self.model.x_keys),
            u_keys=list(self.model.u_keys),
            y_keys=list(self.model.y_keys),
        )


# ============================================================================
# 纯函数辅助
# ============================================================================


def _compute_sizes(model: CompiledModel, category: str) -> dict[str, int]:
    # plan 属性名映射
    plan_attr = {
        "x": "continuous_states_plan",
        "xdot": "continuous_tangents_plan",
        "u": "inputs_plan",
        "y": "outputs_plan",
    }
    plan = getattr(model.plan, plan_attr[category])
    return {key: size for _, size, _, key in plan}


def _build_slices(keys: list[str], sizes: dict[str, int]) -> dict[str, slice]:
    off = 0
    result: dict[str, slice] = {}
    for k in keys:
        sz = sizes[k]
        result[k] = slice(off, off + sz)
        off += sz
    return result


def _build_z0(
    nx: int,
    nu: int,
    x_slices: dict[str, slice],
    u_slices: dict[str, slice],
    spec: TrimSpec,
) -> np.ndarray:
    z0 = np.zeros(nx + nu)

    for key, guess_val in spec.initial_guess.items():
        slc = x_slices.get(key) or u_slices.get(key)
        if slc is not None:
            n = slc.stop - slc.start
            arr = _constraint_vector(guess_val, n, f"initial_guess[{key!r}]")
            z0[
                nx + slc.start if key in u_slices else slc.start : (
                    nx + slc.stop if key in u_slices else slc.stop
                )
            ] = arr

    # state_value as fallback initial guess
    for key, sv_val in spec.state_value.items():
        if sv_val is not None and key not in spec.initial_guess:
            slc = x_slices.get(key)
            if slc is not None:
                z0[slc] = _constraint_vector(sv_val, slc.stop - slc.start, key)

    return z0


def _constraint_vector(
    value: float | np.ndarray | list[float],
    size: int,
    label: str,
) -> np.ndarray:
    arr = np.atleast_1d(np.asarray(value, dtype=float)).reshape(-1)
    if arr.size == 1:
        return np.full(size, float(arr[0]))
    if arr.size != size:
        raise ValueError(f"{label} has size {arr.size}, expected 1 or {size}.")
    return arr


def _bound_vector(
    value: float | np.ndarray | None,
    size: int,
    default: float,
    label: str,
) -> list[float]:
    if value is None:
        return [default] * size
    return _constraint_vector(value, size, label).tolist()
