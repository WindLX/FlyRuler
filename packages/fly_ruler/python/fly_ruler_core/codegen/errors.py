"""把合法 FlyRuler IR 降级到某个后端时抛出的稳定错误。"""

from __future__ import annotations


class BackendCapabilityError(NotImplementedError):
    """所选后端无法实现某个合法 IR 算子时抛出的错误。

    Args:
        backend: 目标后端名。
        operation: 触发该错误的表达式算子名。
        path: 该表达式在模型中的路径。
        reason: 后端无法保持该算子语义的具体原因。
    """

    code = "flyruler.codegen.backend_capability"
    """稳定的错误码，用于按类别识别该异常。"""

    def __init__(
        self,
        *,
        backend: str,
        operation: str,
        path: str,
        reason: str,
    ) -> None:
        """记录后端、算子与表达式路径，并把它们写进错误消息。

        Args:
            backend: 目标后端名。
            operation: 触发该错误的表达式算子名。
            path: 该表达式在模型中的路径。
            reason: 后端无法保持该算子语义的具体原因。
        """
        self.backend = backend
        """目标后端名。"""
        self.operation = operation
        """触发该错误的表达式算子名。"""
        self.path = path
        """该表达式在模型中的路径。"""
        self.reason = reason
        """后端无法保持该算子语义的具体原因。"""
        location = f"backend={backend} operation={operation} path={path}"
        super().__init__(f"[{self.code}] {location}: {reason}")


__all__ = ["BackendCapabilityError"]
