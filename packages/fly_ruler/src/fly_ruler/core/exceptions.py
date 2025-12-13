class FlyRulerError(Exception):
    """FlyRuler 框架的所有自定义异常的基类。"""

    def __init__(self, message: str, context: str | None = None):
        self.message = message
        self.context = context  # e.g., "Block: aircraft.aero"
        super().__init__(self._format_msg())

    def _format_msg(self) -> str:
        if self.context:
            return f"[{self.context}] {self.message}"
        return self.message


# --- Level 1: 定义与构建错误 (Definition Layer) ---


class DefinitionError(FlyRulerError):
    """用户在定义 Block 或 System 时发生的错误 (如命名冲突、类型错误)。"""

    pass


class PortError(DefinitionError):
    """端口定义或访问错误。"""

    pass


class SerializationError(DefinitionError):
    """序列化或反序列化过程中发生的错误。"""

    pass


# --- Level 2: 编译期错误 (Compilation Layer) ---


class CompilationError(FlyRulerError):
    """编译器在处理计算图时发生的错误。"""

    pass


class ConnectionError(CompilationError):
    """连接错误 (未连接的端口、形状不匹配、找不到路径)。"""

    pass


class AlgebraicLoopError(CompilationError):
    """检测到代数环。"""

    pass


class ShapeMismatchError(CompilationError):
    """连接的两个端口形状不兼容。"""

    def __init__(self, src_shape: tuple, tgt_shape: tuple, context: str | None = None):
        msg = f"Shape mismatch: Source {src_shape} cannot feed into Target {tgt_shape}"
        super().__init__(msg, context)


class DerivativeMissingError(CompilationError):
    """声明了状态但未计算导数。"""

    pass


# --- Level 3: 运行期错误 (Runtime Layer) ---


class SimulationError(FlyRulerError):
    """仿真执行过程中发生的错误 (数值发散、求解器失败)。"""

    pass


class BackendError(SimulationError):
    """底层数学后端抛出的错误 (包装了 JAX/CasADi 的原生错误)。"""

    pass


class ExecutionError(SimulationError):
    """执行步骤中发生的错误 (如输入回调失败、状态更新失败)。"""

    pass
