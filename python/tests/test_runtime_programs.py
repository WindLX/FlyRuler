from __future__ import annotations

from typing import Any

import numpy as np
from fly_ruler_core.core.runtime.backend import MathBackend
from fly_ruler_core.core.runtime.evaluator import (
    EvalContext,
    eval_constraints,
    eval_dynamics,
    eval_next_step,
    lower_expr_node,
)
from fly_ruler_core.core.runtime.types import SymbolGroup


class _RuntimeBackend(MathBackend[Any]):
    interpolator_builds = 0

    @staticmethod
    def asarray(data: Any) -> np.ndarray:
        return np.asarray(data, dtype=float)

    @staticmethod
    def scalar(value: float) -> np.ndarray:
        return np.asarray([value], dtype=float)

    @staticmethod
    def vector(data: Any) -> np.ndarray:
        return np.asarray(data, dtype=float).flatten()

    @staticmethod
    def matrix(data: Any) -> np.ndarray:
        return np.asarray(data, dtype=float)

    @staticmethod
    def create_interpolator(
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: str = "linear",
        n_out: int | None = None,
        name: str | None = None,
    ) -> Any:
        _RuntimeBackend.interpolator_builds += 1

        def _fn(coords: list[Any]) -> np.ndarray:
            coord = float(np.asarray(coords[0]).reshape(-1)[0])
            grid = np.asarray(grid_points[0], dtype=float)
            vals = np.asarray(values, dtype=float)
            return np.asarray([np.interp(coord, grid, vals)], dtype=float)

        return _fn


_RuntimeBackend.__abstractmethods__ = frozenset()


# Use a minimal mock that duck-types PyBlockProgram / PyExprNode
class _MockPyExprNode:
    def __init__(self, data: dict):
        self._data = data

    @property
    def kind(self) -> str:
        return self._data["kind"]

    @property
    def name(self) -> str | None:
        return self._data.get("name")

    @property
    def path(self) -> str | None:
        return self._data.get("path")

    @property
    def signal_kind(self) -> str | None:
        return self._data.get("signal_kind")

    @property
    def dim(self) -> list[int] | None:
        return self._data.get("dim")

    @property
    def dtype(self) -> str | None:
        return self._data.get("dtype")

    @property
    def unit(self) -> str | None:
        return self._data.get("unit")

    @property
    def description(self) -> str | None:
        return self._data.get("description")

    @property
    def expr(self):
        inner = self._data.get("expr")
        return _MockPyExprNode(inner) if inner is not None else None

    @property
    def expr_id(self) -> str | None:
        return self._data.get("expr_id")

    @property
    def op(self) -> str | None:
        return self._data.get("op")

    @property
    def args(self):
        args = self._data.get("args", []) or []
        return [_MockPyExprNode(a) for a in args]

    @property
    def kwargs(self) -> dict[str, Any] | None:
        kw = self._data.get("kwargs", {}) or {}
        return {k: _MockPyExprNode(v) for k, v in kw.items()}

    @property
    def shape(self) -> list[int] | None:
        return self._data.get("shape")

    @property
    def value(self) -> Any:
        return self._data.get("value")

    @property
    def items(self):
        items = self._data.get("items", []) or []
        return [_MockPyExprNode(i) for i in items]

    @property
    def resource_kind(self) -> str | None:
        return self._data.get("resource_kind")

    @property
    def data(self) -> Any:
        return self._data.get("data")


class _MockBlockProgramEntry:
    def __init__(self, data: dict):
        self._data = data

    @property
    def path(self) -> str:
        return self._data.get("path", "")

    @property
    def name(self) -> str:
        return self._data["name"]

    @property
    def expr(self):
        return _MockPyExprNode(self._data["expr"])


class _MockBlockProgram:
    def __init__(self, data: dict):
        self._data = data

    @property
    def state_outputs(self):
        return {
            k: _MockPyExprNode(v)
            for k, v in (self._data.get("state_outputs", {}) or {}).items()
        }

    @property
    def input_outputs(self):
        return {
            k: _MockPyExprNode(v)
            for k, v in (self._data.get("input_outputs", {}) or {}).items()
        }

    @property
    def dynamics_entries(self):
        entries = self._data.get("dynamics_entries", []) or []
        return [_MockBlockProgramEntry(e) for e in entries]

    @property
    def next_step_entries(self):
        entries = self._data.get("next_step_entries", []) or []
        return [_MockBlockProgramEntry(e) for e in entries]

    @property
    def constraint_entries(self):
        entries = self._data.get("constraint_entries", []) or []
        return [_MockBlockProgramEntry(e) for e in entries]

    @property
    def effects(self):
        return {
            k: _MockPyExprNode(v)
            for k, v in (self._data.get("effects", {}) or {}).items()
        }


def _signal_node(path: str, dim: list[int] = [1]) -> dict[str, Any]:
    return {
        "kind": "signal",
        "name": path.rsplit("::", 1)[-1],
        "path": path,
        "signal_kind": "input",
        "dim": dim,
        "expr": None,
    }


def _literal_scalar(value: float) -> dict[str, Any]:
    return {
        "kind": "literal",
        "dtype": "Float",
        "shape": [],
        "value": value,
    }


def _mock_node(data):
    return _MockPyExprNode(data)


def _mock_block(data):
    return _MockBlockProgram(data)


def test_eval_dynamics_uses_local_names() -> None:
    env = {"Root.block::u": np.asarray([2.0])}
    block = _mock_block(
        {
            "dynamics_entries": [{"name": "x", "expr": _signal_node("Root.block::u")}],
        }
    )

    dyn = eval_dynamics(_RuntimeBackend, block, env, EvalContext())
    np.testing.assert_allclose(dyn["x"], np.asarray([2.0]))


def test_eval_next_step_uses_local_names() -> None:
    env = {"Root.block::u": np.asarray([2.0])}
    block = _mock_block(
        {
            "next_step_entries": [{"name": "z", "expr": _literal_scalar(3.0)}],
        }
    )

    nxt = eval_next_step(_RuntimeBackend, block, env, EvalContext())
    np.testing.assert_allclose(nxt["z"], np.asarray([3.0]))


def test_eval_constraints_uses_local_names() -> None:
    env = {"Root.block::u": np.asarray([2.0])}
    block = _mock_block(
        {
            "constraint_entries": [{"name": "x", "expr": _literal_scalar(7.0)}],
        }
    )

    constrained = eval_constraints(
        _RuntimeBackend,
        block,
        env,
        SymbolGroup({"x": np.asarray([1.0])}),
        EvalContext(),
    )
    np.testing.assert_allclose(constrained["x"], np.asarray([7.0]))


def test_resource_call_reuses_runtime_cache() -> None:
    _RuntimeBackend.interpolator_builds = 0
    node = _mock_node(
        {
            "kind": "expr",
            "op": "resource_call",
            "args": [
                {
                    "kind": "signal",
                    "name": "u",
                    "path": "Root.plant::u",
                    "signal_kind": "input",
                    "dim": [1],
                    "expr": None,
                }
            ],
            "kwargs": {
                "resource": {
                    "kind": "resource",
                    "path": "Root::lookup",
                    "name": "lookup",
                    "resource_kind": "interpolator",
                    "data": {
                        "grid_points": [[0.0, 1.0]],
                        "values": [0.0, 10.0],
                        "method": "linear",
                        "n_out": 1,
                    },
                }
            },
        }
    )
    env = {"Root.plant::u": np.asarray([0.5])}
    context = EvalContext()

    first = lower_expr_node(_RuntimeBackend, node, env, context)
    second = lower_expr_node(_RuntimeBackend, node, env, context)

    np.testing.assert_allclose(first, np.asarray([5.0]))
    np.testing.assert_allclose(second, np.asarray([5.0]))
    assert _RuntimeBackend.interpolator_builds == 1
