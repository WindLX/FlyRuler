from fly_ruler.backends import CasADiBackend
from fly_ruler.serializers.system_serializer import SystemSerializer
from fly_ruler.serializers.schema import SystemData


class SystemService:
    def __init__(self):
        # 预先初始化序列化器，指定使用 Casadi 后端
        self.serializer = SystemSerializer(backend_cls=CasADiBackend)

    def validate_system(self, data: SystemData) -> bool:
        """
        尝试反序列化系统。如果成功，说明结构合法。
        失败会抛出异常，由 Controller 层捕获。
        """
        # load 方法会自动检查端口连接、类型匹配、循环引用等
        self.serializer.load(data)
        return True

    def compile_system(self, data: SystemData):
        # 这里预留给未来的仿真逻辑
        system = self.serializer.load(data)
        # return system.compile()
        pass


system_service = SystemService()
