"""Common expression-lowering helpers shared by generated-code backends."""

from __future__ import annotations

from abc import ABC, abstractmethod

from .._core import PyExprNode


class ExpressionLoweringCommon(ABC):
    """Shared dispatch and node helpers for source-code expression lowering."""

    @property
    @abstractmethod
    def _alias(self) -> str: ...

    @abstractmethod
    def _literal_py(self, value: object) -> str: ...

    @abstractmethod
    def _empty_array_expr(self) -> str: ...

    def lower_expr(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        kind = node.kind
        if kind == "signal":
            return self._lower_signal(node, var_env)
        if kind == "literal":
            return self._lower_literal(node)
        if kind == "expr":
            return self._lower_expr(node, var_env)
        if kind == "list":
            return self._lower_list(node, var_env)
        if kind == "resource":
            return self._lower_resource(node)
        return f"{self._empty_array_expr()}  # unknown kind: {kind}"

    @abstractmethod
    def _lower_expr(self, node: PyExprNode, var_env: dict[str, str]) -> str: ...

    def _lower_signal(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        path = node.path or ""
        name = node.name or ""

        if path and path in var_env:
            return var_env[path]
        if name and name in var_env:
            return var_env[name]

        inner = node.expr
        if inner is not None:
            return self.lower_expr(inner, var_env)

        raise KeyError(f"No variable mapping for signal '{path or name}'")

    def _lower_literal(self, node: PyExprNode) -> str:
        value = node.value
        if value is None:
            return self._empty_array_expr()
        return self._literal_py(value)

    def _lower_resource_call(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        resource_node = (node.kwargs or {}).get("resource")
        if resource_node is None or resource_node.kind != "resource":
            raise ValueError("resource_call requires a resource declaration in kwargs.")
        resource_path = resource_node.path or ""

        args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
        args_str = ", ".join(args_lowered)
        return f"_RESOURCES[{resource_path!r}]([{args_str}])"

    def _lower_list(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        items = node.items or []
        lowered = [self.lower_expr(item, var_env) for item in items]
        return "[" + ", ".join(lowered) + "]"

    def _lower_resource(self, node: PyExprNode) -> str:
        path = node.path or ""
        return f"_RESOURCES[{path!r}]"

    def _slice_literal(self, value: object) -> str | None:
        if not isinstance(value, dict) or value.get("_type") != "slice":
            return None
        start = value.get("start")
        stop = value.get("stop")
        step = value.get("step")
        s_start = str(start) if start is not None else ""
        s_stop = str(stop) if stop is not None else ""
        if step is not None:
            return f"{s_start}:{s_stop}:{step}"
        return f"{s_start}:{s_stop}"
