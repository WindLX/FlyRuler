"""Build a deterministic block-local expression program from IR trees.

FlyRuler's authoring API preserves expression identity with ``expr_id``, but
the persisted IR is intentionally a tree: every Block output contains a full
copy of the expression needed to compute it.  Recursively lowering each output
therefore duplicates shared air-data, lookup tables, and force calculations in
the generated Python source and in the JAX trace.

This module converts all roots of one Block execution phase into a compact SSA
program.  ``expr_id`` is used only to avoid revisiting a copied subtree.  CSE
itself uses a semantic SHA-256 fingerprint, so two independent authoring
sessions produce identical programs and the result remains compatible with
artifact keys that deliberately ignore session-local expression IDs.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from ..._core import PyExprNode


@dataclass(frozen=True)
class ExpressionBinding:
    """One topologically ordered SSA assignment before backend lowering."""

    name: str
    operation: str
    shape: tuple[int, ...]
    node: PyExprNode


@dataclass(frozen=True)
class ExpressionResult:
    """A Block result root and its shared temporary, when one exists."""

    target: str
    node: PyExprNode
    reference: str | None


@dataclass(frozen=True)
class ExpressionProgram:
    """Deterministic SSA graph shared by all results in one Block phase."""

    bindings: tuple[ExpressionBinding, ...]
    results: tuple[ExpressionResult, ...]
    references: Mapping[str, str]


@dataclass(frozen=True)
class LoweredAssignment:
    """Backend source for one SSA assignment."""

    name: str
    operation: str
    shape: tuple[int, ...]
    code: str


@dataclass(frozen=True)
class LoweredResult:
    """Backend source used to populate one Block result entry."""

    target: str
    code: str


@dataclass(frozen=True)
class LoweredExpressionProgram:
    """Template-ready expression program returned by a concrete lowerer."""

    assignments: tuple[LoweredAssignment, ...]
    results: tuple[LoweredResult, ...]


def build_expression_program(
    roots: Sequence[tuple[str, PyExprNode]],
) -> ExpressionProgram:
    """Deduplicate and topologically order one Block phase's expression roots.

    The nested visitor intentionally keeps canonicalization in one place.  A
    physical signal is identified by its complete path and metadata; an
    expression signal with an empty path is transparent and inherits the
    fingerprint of its inner expression.  Keyword arguments are sorted while
    positional arguments retain order, matching operation semantics.
    """

    bindings: list[ExpressionBinding] = []
    binding_by_fingerprint: dict[str, ExpressionBinding] = {}
    fingerprint_by_expr_id: dict[str, str] = {}
    references: dict[str, str] = {}

    def visit(node: PyExprNode) -> str:
        expr_id = node.expr_id
        if expr_id is not None and expr_id in fingerprint_by_expr_id:
            fingerprint = fingerprint_by_expr_id[expr_id]
            binding = binding_by_fingerprint.get(fingerprint)
            if binding is not None:
                references[expr_id] = binding.name
            return fingerprint

        if node.kind == "signal":
            # Physical signals are leaves even if their declaration retains an
            # authoring expression.  Empty-path expression wrappers are the
            # only signals that should be transparent during code generation.
            if not (node.path or "") and node.expr is not None:
                fingerprint = visit(node.expr)
                binding = binding_by_fingerprint.get(fingerprint)
                if expr_id is not None:
                    fingerprint_by_expr_id[expr_id] = fingerprint
                    if binding is not None:
                        references[expr_id] = binding.name
                return fingerprint
            semantic: object = {
                "kind": "signal",
                "path": node.path or "",
                "name": node.name or "",
                "signal_kind": node.signal_kind or "",
                "shape": node.dim or [],
                "dtype": node.dtype or "",
            }
        elif node.kind == "literal":
            semantic = {
                "kind": "literal",
                "shape": node.shape or [],
                "dtype": node.dtype or "",
                "value": node.value,
            }
        elif node.kind == "resource":
            semantic = {
                "kind": "resource",
                "path": node.path or "",
                "resource_kind": node.resource_kind or "",
                "shape": node.shape or [],
            }
        elif node.kind == "index":
            semantic = {
                "kind": "index",
                "items": [
                    {
                        "kind": item.kind,
                        "value": item.value,
                        "start": item.start,
                        "stop": item.stop,
                        "step": item.step,
                    }
                    for item in node.index_items or []
                ],
            }
        elif node.kind == "list":
            semantic = {
                "kind": "list",
                "items": [visit(item) for item in node.items or []],
            }
        elif node.kind == "expr":
            operation = node.op
            if operation is None:
                raise ValueError("Expression node is missing its operation name")
            semantic = {
                "kind": "expr",
                "op": operation,
                "shape": node.shape or [],
                "dtype": node.dtype or "",
                "args": [visit(argument) for argument in node.args or []],
                "kwargs": [
                    (name, visit(argument))
                    for name, argument in sorted((node.kwargs or {}).items())
                ],
            }
        else:
            raise ValueError(f"Unknown expression node kind: {node.kind}")

        encoded = json.dumps(
            semantic,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
        fingerprint = hashlib.sha256(encoded).hexdigest()

        if node.kind == "expr":
            binding = binding_by_fingerprint.get(fingerprint)
            if binding is None:
                operation = node.op or "expr"
                safe_operation = re.sub(r"[^a-zA-Z0-9_]+", "_", operation).strip("_")
                binding = ExpressionBinding(
                    name=f"_e{len(bindings):04d}_{safe_operation or 'expr'}",
                    operation=operation,
                    shape=tuple(node.shape or ()),
                    node=node,
                )
                binding_by_fingerprint[fingerprint] = binding
                bindings.append(binding)
            if expr_id is not None:
                references[expr_id] = binding.name

        if expr_id is not None:
            fingerprint_by_expr_id[expr_id] = fingerprint
        return fingerprint

    results: list[ExpressionResult] = []
    for target, node in roots:
        fingerprint = visit(node)
        binding = binding_by_fingerprint.get(fingerprint)
        results.append(
            ExpressionResult(
                target=target,
                node=node,
                reference=None if binding is None else binding.name,
            )
        )

    return ExpressionProgram(
        bindings=tuple(bindings),
        results=tuple(results),
        references=MappingProxyType(references),
    )
