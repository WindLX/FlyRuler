"""Expression operation registry shared by declaration and runtime lowering."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

LoweringKind = Literal["builtin", "backend", "alias"]


@dataclass(frozen=True)
class OpSpec:
    name: str
    lowering: LoweringKind = "backend"
    backend_name: str | None = None

    @property
    def target(self) -> str:
        return self.backend_name or self.name


_OPS: dict[str, OpSpec] = {
    # Builtins handled directly by evaluator.
    "const": OpSpec("const", "builtin"),
    "identity": OpSpec("identity", "builtin"),
    "add": OpSpec("add", "builtin"),
    "sub": OpSpec("sub", "builtin"),
    "mul": OpSpec("mul", "builtin"),
    "truediv": OpSpec("truediv", "builtin"),
    "matmul": OpSpec("matmul", "builtin"),
    "pow": OpSpec("pow", "alias", "power"),
    "neg": OpSpec("neg", "builtin"),
    "getitem": OpSpec("getitem", "builtin"),
    "resource_call": OpSpec("resource_call", "builtin"),
    # Public fr.math operations.
    "vector": OpSpec("vector"),
    "matrix": OpSpec("matrix"),
    "scalar": OpSpec("scalar"),
    "zeros": OpSpec("zeros"),
    "zeros_like": OpSpec("zeros_like"),
    "ones": OpSpec("ones"),
    "ones_like": OpSpec("ones_like"),
    "eye": OpSpec("eye"),
    "reshape": OpSpec("reshape"),
    "concatenate": OpSpec("concatenate"),
    "stack": OpSpec("stack"),
    "flatten": OpSpec("flatten"),
    "split": OpSpec("split"),
    "squeeze": OpSpec("squeeze"),
    "unsqueeze": OpSpec("unsqueeze"),
    "expand_dims": OpSpec("expand_dims"),
    "sin": OpSpec("sin"),
    "cos": OpSpec("cos"),
    "tan": OpSpec("tan"),
    "asin": OpSpec("asin"),
    "acos": OpSpec("acos"),
    "atan": OpSpec("atan"),
    "atan2": OpSpec("atan2"),
    "sinh": OpSpec("sinh"),
    "cosh": OpSpec("cosh"),
    "tanh": OpSpec("tanh"),
    "asinh": OpSpec("asinh"),
    "acosh": OpSpec("acosh"),
    "atanh": OpSpec("atanh"),
    "exp": OpSpec("exp"),
    "log": OpSpec("log"),
    "log10": OpSpec("log10"),
    "sqrt": OpSpec("sqrt"),
    "power": OpSpec("power"),
    "abs": OpSpec("abs"),
    "sign": OpSpec("sign"),
    "ceil": OpSpec("ceil"),
    "floor": OpSpec("floor"),
    "round": OpSpec("round"),
    "max": OpSpec("max"),
    "min": OpSpec("min"),
    "clip": OpSpec("clip"),
    "transpose": OpSpec("transpose"),
    "dot": OpSpec("dot"),
    "cross": OpSpec("cross"),
    "hadamard": OpSpec("hadamard"),
    "norm": OpSpec("norm"),
    "det": OpSpec("det"),
    "inv": OpSpec("inv"),
    "solve": OpSpec("solve"),
    "eig": OpSpec("eig"),
    "svd": OpSpec("svd"),
    "pinv": OpSpec("pinv"),
    "lu": OpSpec("lu"),
    "cholesky": OpSpec("cholesky"),
    "qr": OpSpec("qr"),
    "where": OpSpec("where", "alias", "if_else"),
    "if_else": OpSpec("if_else"),
    "logic_and": OpSpec("logic_and"),
    "logic_or": OpSpec("logic_or"),
    "logic_not": OpSpec("logic_not"),
    "sum": OpSpec("sum"),
    "mean": OpSpec("mean"),
    "prod": OpSpec("prod"),
    "max_reduce": OpSpec("max_reduce"),
    "min_reduce": OpSpec("min_reduce"),
    "argmax": OpSpec("argmax"),
    "argmin": OpSpec("argmin"),
    "get_at": OpSpec("get_at"),
    "update_at": OpSpec("update_at"),
    "add_at": OpSpec("add_at"),
    "polyval": OpSpec("polyval"),
    "stop_gradient": OpSpec("stop_gradient"),
    "ste": OpSpec("ste"),
    "custom_call": OpSpec("custom_call"),
    "radians": OpSpec("radians"),
    "degrees": OpSpec("degrees"),
}


def get_op(name: str) -> OpSpec:
    try:
        return _OPS[name]
    except KeyError as exc:
        raise ValueError(f"Unknown FlyRuler math op: {name}") from exc


def register_op(spec: OpSpec) -> None:
    _OPS[spec.name] = spec


def op_names() -> set[str]:
    return set(_OPS)
