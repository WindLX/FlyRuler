"""配平求解器核心逻辑。

基于 CasADi 符号计算构建 NLP 问题，使用 IPOPT 等求解器寻找稳态配平点。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, cast

import casadi as ca
import numpy as np
from fly_ruler_core.model.description import VariableInfo
from fly_ruler_core.runtime import (
    BuildValue,
    CasadiDMArray,
    CasadiModel,
    RuntimeInstance,
    providers,
)

from .result import TrimResult
from .spec import TrimSpec

if TYPE_CHECKING:
    from casadi.casadi import _GenericType as _SolverOption


class TrimSolver:
    """基于 CasADi 与 IPOPT 的配平求解器。

    为 SO3 状态自动添加与表示方式对应的流形约束，未显式给出的四元数与旋转矩阵
    初始猜测使用单位存储。

    Examples:
        ```python
        solver = TrimSolver(compiled_model, trim_spec)
        result = solver.solve(verbose=True)
        ```
    """

    def __init__(self, model: CasadiModel, spec: TrimSpec) -> None:
        """保存模型与规格并校验后端、键名与变量尺寸。

        Args:
            model: 以 `providers.casadi` 后端编译的模型。
            spec: 配平规格，定义约束、边界、目标权重与求解器选项。

        Raises:
            TypeError: 模型不是用 CasADi 后端编译的。
            KeyError: 规格中的键不在模型对应的变量键集合中。
        """
        self.model = model
        """以 CasADi 后端编译的模型。"""
        self.spec = spec
        """配平规格。"""

        # 校验后端
        self._validate_casadi_backend()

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
        """确认模型由 CasADi 代码生成后端编译。"""
        if (
            self.model.backend is not providers.casadi
            and self.model.backend.name != "casadi"
        ):
            raise TypeError(
                "TrimSolver requires a model compiled with "
                "compiler.compile(program, target=targets.casadi), "
                "then runtime.bind()."
            )

    def _validate_keys(self) -> None:
        """核对规格中的状态、切空间导数、输入、输出及参数完整路径，拒绝未知引用。"""
        valid_x = set(self.model.x.keys)
        valid_xdot = set(self.model.xdot.keys)
        valid_u = set(self.model.u.keys)
        valid_y = set(self.model.y.keys)
        valid_p = set(self.model.p.keys)

        for d in (self.spec.state_value, self.spec.state_bounds):
            for key in d:
                if key not in valid_x:
                    raise KeyError(f"TrimSpec key {key!r} not in model.x.keys")

        for key in self.spec.state_derivative:
            if key not in valid_xdot:
                raise KeyError(f"TrimSpec key {key!r} not in model.xdot.keys")

        for d in (self.spec.input_value, self.spec.input_bounds):
            for key in d:
                if key not in valid_u:
                    raise KeyError(f"TrimSpec key {key!r} not in model.u.keys")

        for d in (self.spec.output_value, self.spec.output_bounds):
            for key in d:
                if key not in valid_y:
                    raise KeyError(f"TrimSpec key {key!r} not in model.y.keys")

        for key in self.spec.param_value:
            if key not in valid_p:
                raise KeyError(f"TrimSpec key {key!r} not in model.p.keys")

        valid_guess = valid_x | valid_u
        for key in self.spec.initial_guess:
            if key not in valid_guess:
                raise KeyError(
                    f"TrimSpec initial_guess key {key!r} must be in "
                    "model.x.keys or model.u.keys"
                )

    def solve(self, verbose: bool = False) -> TrimResult:
        """构建并求解配平 NLP 问题。

        约束来自状态、输入与输出的取值和边界、状态导数目标以及 SO3 流形；
        目标函数最小化输入平方与未约束状态导数的平方和。

        Args:
            verbose: 是否打印 IPOPT 求解过程与计时信息。

        Returns:
            配平结果，含最优状态、输入、数值评估得到的输出与状态导数及求解统计。

        Raises:
            ValueError: 模型缺少向量布局、SO3 表示不受支持、SO3 初始值非法，
                或初始猜测在目标、约束或雅可比上产生非有限值。
            KeyError: 约束中引用了不在任何变量切片中的键。
        """
        # 1. 符号变量
        x_sym = ca.SX.sym("x", self._nx)  # type: ignore
        u_sym = ca.SX.sym("u", self._nu)  # type: ignore

        # 固定离散状态 & 参数
        t_sym = ca.SX.zeros(1)  # type: ignore
        n_xd = self.model.n_xd
        xd_fixed = ca.SX.zeros(n_xd)  # type: ignore
        p_values: dict[str | VariableInfo, BuildValue[CasadiDMArray]] = {
            key: cast(
                BuildValue[CasadiDMArray],
                np.asarray(value, dtype=np.float64).reshape(-1),
            )
            for key, value in self.spec.param_value.items()
        }
        p_fixed = self.model.to_numpy(self.model.p.build(p_values))

        # 2. 调用 continuous_fn → 符号表达式
        symbolic = self.model.sx.continuous_fn(
            t_sym,
            x_sym,
            xd_fixed,
            u_sym,
            p_fixed,
        )
        x_dot_vec = ca.vec(symbolic.xdot)
        y_vec = ca.vec(symbolic.y)

        # 3. 切片映射
        x_slices = _build_slices(self.model.x.keys, self._x_sizes)
        xdot_slices = _build_slices(self.model.xdot.keys, self._xdot_sizes)
        u_slices = _build_slices(self.model.u.keys, self._u_sizes)
        y_slices = _build_slices(self.model.y.keys, self._y_sizes)

        def _get(flat: ca.SX, key: str) -> ca.SX:
            """按当前变量空间切片定位约束符号，找不到指定完整路径时报告错误。"""
            slc = (
                x_slices.get(key)
                or xdot_slices.get(key)
                or u_slices.get(key)
                or y_slices.get(key)
            )
            if slc is None:
                raise KeyError(f"Key '{key}' not found")
            return cast(ca.SX, flat[slc.start : slc.stop])

        # 4. 构建约束
        g: list[ca.SX] = []
        g_labels: list[str] = []
        lbg: list[float] = []
        ubg: list[float] = []

        def _add_eq(sym_expr: ca.SX, target: float | np.ndarray, label: str) -> None:
            """广播或核对目标维数，追加等式残差、零上下界与对应诊断标签。"""
            n = int(sym_expr.numel())
            target_vec = _constraint_vector(target, n, "equality target")
            expr = sym_expr - ca.DM(target_vec)
            g.append(expr)
            g_labels.extend([label] * n)
            lbg.extend([0.0] * n)
            ubg.extend([0.0] * n)

        def _add_bound(
            sym_expr: ca.SX,
            lb: float | np.ndarray | None,
            ub: float | np.ndarray | None,
            label: str,
        ) -> None:
            """追加符号量及逐元素上下界；None 一侧使用相应无穷界。"""
            g.append(sym_expr)
            n = int(sym_expr.numel())
            g_labels.extend([label] * n)
            lbg.extend(_bound_vector(lb, n, -np.inf, "lower bound"))
            ubg.extend(_bound_vector(ub, n, np.inf, "upper bound"))

        fixed_states = {
            path for path, value in self.spec.state_value.items() if value is not None
        }
        manifold_segments = [
            pair.storage
            for pair in self.model.state_pairs
            if pair.storage.manifold == "SO3"
        ]
        for storage in manifold_segments:
            if storage.path in fixed_states:
                continue
            storage_sym = x_sym[storage.start : storage.stop]
            label = f"{storage.path} manifold"
            if storage.representation == "Quaternion":
                _add_eq(ca.dot(storage_sym, storage_sym), 1.0, label)
            elif storage.representation == "RotationMatrix":
                c0 = ca.vertcat(storage_sym[0], storage_sym[3], storage_sym[6])
                c1 = ca.vertcat(storage_sym[1], storage_sym[4], storage_sym[7])
                c2 = ca.vertcat(storage_sym[2], storage_sym[5], storage_sym[8])
                _add_eq(
                    ca.vertcat(
                        ca.dot(c0, c0),
                        ca.dot(c1, c1),
                        ca.dot(c0, c1),
                        c2 - ca.cross(c0, c1),
                    ),
                    np.array([1.0, 1.0, 0.0, 0.0, 0.0, 0.0]),
                    label,
                )
            else:
                raise ValueError(
                    f"unsupported SO3 representation {storage.representation!r} "
                    f"for {storage.path}"
                )

        for key, val in self.spec.state_value.items():
            if val is not None:
                _add_eq(_get(x_sym, key), val, key)

        for key, (lb, ub) in self.spec.state_bounds.items():
            _add_bound(_get(x_sym, key), lb, ub, key)

        for key, target in self.spec.state_derivative.items():
            slc = xdot_slices[key]
            _add_eq(x_dot_vec[slc.start : slc.stop], target, key)

        for key, val in self.spec.input_value.items():
            if val is not None:
                _add_eq(_get(u_sym, key), val, key)

        for key, (lb, ub) in self.spec.input_bounds.items():
            _add_bound(_get(u_sym, key), lb, ub, key)

        for key, val in self.spec.output_value.items():
            if val is not None:
                _add_eq(_get(y_vec, key), val, key)

        for key, (lb, ub) in self.spec.output_bounds.items():
            _add_bound(_get(y_vec, key), lb, ub, key)

        # 5. 目标: 最小化 u² + 未约束导数²
        w_u = self.spec.objective_weights["u"]
        w_xd = self.spec.objective_weights["x_dot"]
        obj = ca.SX(0)
        if self._nu > 0:
            obj += w_u * ca.dot(u_sym, u_sym)
        constrained_xd = set(self.spec.state_derivative.keys())
        for key in self.model.x.keys:
            if key not in constrained_xd:
                derivative = x_dot_vec[xdot_slices[key].start : xdot_slices[key].stop]
                obj += w_xd * ca.dot(derivative, derivative)

        # 6. 初始猜测
        z0 = _build_z0(self._nx, self._nu, x_slices, u_slices, self.spec)
        for storage in manifold_segments:
            storage_slice = storage.slice
            value = z0[storage_slice]
            explicitly_initialized = (
                storage.path in self.spec.initial_guess or storage.path in fixed_states
            )
            if not explicitly_initialized:
                if storage.representation == "Quaternion":
                    z0[storage_slice] = np.array([1.0, 0.0, 0.0, 0.0])
                elif storage.representation == "RotationMatrix":
                    z0[storage_slice] = np.eye(3).reshape(-1)
                continue
            if not np.isfinite(value).all():
                raise ValueError(f"SO3 initial value for {storage.path} must be finite")
            if storage.representation == "Quaternion":
                norm = float(np.linalg.norm(value))
                if norm <= 1.0e-12:
                    raise ValueError(
                        f"SO3 quaternion initial value for {storage.path} "
                        "must be non-zero"
                    )
                if storage.path in fixed_states and not np.isclose(
                    norm, 1.0, rtol=1.0e-8, atol=1.0e-8
                ):
                    raise ValueError(
                        f"fixed SO3 quaternion {storage.path} must have unit norm"
                    )
            elif storage.representation == "RotationMatrix":
                matrix = value.reshape(3, 3)
                if (
                    np.linalg.norm(matrix[:, 0]) <= 1.0e-12
                    or np.linalg.norm(matrix[:, 1]) <= 1.0e-12
                    or np.linalg.norm(np.cross(matrix[:, 0], matrix[:, 1])) <= 1.0e-12
                ):
                    raise ValueError(
                        f"SO3 rotation-matrix initial value for {storage.path} "
                        "must have independent first two columns"
                    )
                if storage.path in fixed_states and (
                    not np.allclose(
                        matrix.T @ matrix,
                        np.eye(3),
                        rtol=1.0e-8,
                        atol=1.0e-8,
                    )
                    or not np.isclose(
                        np.linalg.det(matrix), 1.0, rtol=1.0e-8, atol=1.0e-8
                    )
                ):
                    raise ValueError(
                        f"fixed SO3 rotation matrix {storage.path} must be "
                        "right-handed and orthonormal"
                    )

        # 7. NLP & 求解
        z_sym = cast(ca.SX, ca.vertcat(x_sym, u_sym))
        g_vec = ca.vertcat(*g) if g else ca.SX.zeros(0)

        z_labels = [
            key for key in self.model.x.keys for _ in range(self._x_sizes[key])
        ] + [key for key in self.model.u.keys for _ in range(self._u_sizes[key])]
        initial_fn = ca.Function(
            "trim_initial_diagnostics",
            [z_sym],
            [obj, g_vec, ca.gradient(obj, z_sym), ca.jacobian(g_vec, z_sym)],
        )
        initial_obj, initial_g, initial_gradient, initial_jacobian = initial_fn(z0)
        objective_value = self.model.to_numpy(initial_obj).reshape(-1)
        constraint_value = self.model.to_numpy(initial_g).reshape(-1)
        gradient_value = self.model.to_numpy(initial_gradient).reshape(-1)
        jacobian_value = self.model.to_numpy(initial_jacobian)
        issues: list[str] = []
        if not np.isfinite(objective_value).all():
            issues.append("objective")
        for index in np.flatnonzero(~np.isfinite(constraint_value))[:8]:
            issues.append(f"constraint[{g_labels[index]}]")
        for index in np.flatnonzero(~np.isfinite(gradient_value))[:8]:
            issues.append(f"objective gradient[{z_labels[index]}]")
        for row, column in np.argwhere(~np.isfinite(jacobian_value))[:8]:
            issues.append(f"constraint Jacobian[{g_labels[row]} <- {z_labels[column]}]")
        if issues:
            raise ValueError(
                "trim initial guess produced non-finite values: " + ", ".join(issues)
            )

        opts: dict[str, object] = {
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
            "trim",
            self.spec.solver_name,
            {"x": z_sym, "f": obj, "g": g_vec},
            cast("Mapping[str, _SolverOption]", opts),
        )
        sol = solver(
            x0=z0, lbg=lbg if lbg else ca.DM([]), ubg=ubg if ubg else ca.DM([])
        )

        success = bool(solver.stats()["success"])
        stats = cast(dict[str, object], dict(solver.stats()))

        z_opt = self.model.to_numpy(sol["x"]).reshape(-1)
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
        x_dot_eval, y_eval = eval_fn(x_opt, u_opt)  # type: ignore
        x_dot_val = self.model.to_numpy(x_dot_eval).reshape(-1)
        y_val = self.model.to_numpy(y_eval).reshape(-1)

        return TrimResult(
            success=success,
            x_opt=x_opt,
            u_opt=u_opt,
            y_opt=y_val,
            x_dot_opt=x_dot_val,
            stats=stats,
            x_keys=list(self.model.x.keys),
            u_keys=list(self.model.u.keys),
            y_keys=list(self.model.y.keys),
        )


# ============================================================================
# 纯函数辅助
# ============================================================================


def _compute_sizes(model: RuntimeInstance, category: str) -> dict[str, int]:
    """取得指定变量空间各完整路径的元素数，拒绝未知空间类别。"""
    if category == "x":
        infos = model.x.infos
    elif category == "xdot":
        infos = model.xdot.infos
    elif category == "u":
        infos = model.u.infos
    elif category == "y":
        infos = model.y.infos
    else:
        raise ValueError(f"unknown variable category {category!r}")
    return {info.path: info.size for info in infos}


def _build_slices(keys: list[str], sizes: dict[str, int]) -> dict[str, slice]:
    """按给定路径顺序累加元素数并交付半开切片，不重新排序变量。"""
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
    """构造状态与输入组成的初猜向量，并按规范切片应用显式猜测与固定值。"""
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
    """把标量广播到 size 个元素，或要求数组恰有 size 项；维数不符带标签报错。"""
    arr = np.asarray(value, dtype=float).reshape(-1)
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
    """把缺省边界展开为 default，否则按约束广播规则生成逐元素边界。"""
    if value is None:
        return [default] * size
    return _constraint_vector(value, size, label).tolist()
