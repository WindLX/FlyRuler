"""Stable errors raised while lowering a valid FlyRuler IR to one backend."""

from __future__ import annotations


class BackendCapabilityError(NotImplementedError):
    """An operation is valid IR but unavailable on the selected backend."""

    code = "flyruler.codegen.backend_capability"

    def __init__(
        self,
        *,
        backend: str,
        operation: str,
        path: str,
        reason: str,
    ) -> None:
        self.backend = backend
        self.operation = operation
        self.path = path
        self.reason = reason
        location = f"backend={backend} operation={operation} path={path}"
        super().__init__(f"[{self.code}] {location}: {reason}")
