from typing import Type, Any, Generic

from fly_ruler.core import System, MathBackend, Mou
from fly_ruler.blocks.register import global_registry
from .schema import SystemData, BlockInstanceData, ConnectionData

# 定义特殊的 IO Block 类型标识符
IO_TYPE_INPUT = "__SystemInput__"
IO_TYPE_OUTPUT = "__SystemOutput__"


class SystemSerializer(Generic[Mou]):
    def __init__(self, backend_cls: Type[MathBackend[Mou]]):
        self.backend_cls = backend_cls

    def dump(
        self, system: System[Mou], ui_metadata: dict[str, Any] | None = None
    ) -> SystemData:
        """
        将 System 对象序列化为 SystemData (DTO)。
        在这里我们将 expose_input/output 转换为虚拟的 IO Block。
        """
        ui_metadata = ui_metadata or {}
        blocks_data = []
        connections_data = []

        # 1. 处理真实的 Subsystems
        for name, block in system.subsystems.items():
            # 获取 type_id (假设注册时用的是类名，或者 block 类上有 __type_id__)
            # 这里需要一种反向查找机制，或者在 Block 实例里存了 type_id
            # 简单起见，假设 block.__class__.__name__ 就是 type_id
            type_id = block.__class__.__name__

            # 获取 config (转为 dict)
            config_dict = block.config.model_dump()

            # 获取 UI 数据 (如果前端传进来了，从 ui_metadata 拿，否则为空)
            ui = ui_metadata.get(name, {})

            blocks_data.append(
                BlockInstanceData(
                    name=name, type_id=type_id, config=config_dict, ui_data=ui
                )
            )

        # 2. 处理真实的 Connections
        for conn in system.connections:
            connections_data.append(
                ConnectionData(
                    src_block=conn.src_block,
                    src_port=conn.src_port,
                    tgt_block=conn.tgt_block,
                    tgt_port=conn.tgt_port,
                )
            )

        # 3. [关键步骤] 将 expose_input 转换为虚拟 Input Block 和连接
        # input_map: sys_port_name -> (internal_blk, internal_port)
        for sys_port, (int_blk, int_port) in system.input_map.items():
            # 创建一个虚拟的 Input Block 名称，例如 "Input_cmd"
            # 注意：前端通常希望这个 Block 的名字就是端口名，或者用户命名的 Block
            # 这里假设 sys_port 就是用户给 IO Block 起的名字
            io_block_name = sys_port

            # 添加虚拟 Block
            blocks_data.append(
                BlockInstanceData(
                    name=io_block_name,
                    type_id=IO_TYPE_INPUT,
                    config={},  # Input Block 通常没有配置，或者只有数据类型配置
                    ui_data=ui_metadata.get(io_block_name, {}),
                )
            )

            # 添加虚拟连接: InputBlock.out -> InternalBlock.port
            # 假设 Input Block 只有一个输出端口叫 "out"
            connections_data.append(
                ConnectionData(
                    src_block=io_block_name,
                    src_port="out",
                    tgt_block=int_blk,
                    tgt_port=int_port,
                )
            )

        # 4. [关键步骤] 将 expose_output 转换为虚拟 Output Block 和连接
        for sys_port, (int_blk, int_port) in system.output_map.items():
            io_block_name = sys_port

            blocks_data.append(
                BlockInstanceData(
                    name=io_block_name,
                    type_id=IO_TYPE_OUTPUT,
                    config={},
                    ui_data=ui_metadata.get(io_block_name, {}),
                )
            )

            # 添加虚拟连接: InternalBlock.port -> OutputBlock.in
            connections_data.append(
                ConnectionData(
                    src_block=int_blk,
                    src_port=int_port,
                    tgt_block=io_block_name,
                    tgt_port="in",
                )
            )

        return SystemData(
            name=system.name, blocks=blocks_data, connections=connections_data
        )

    def load(self, data: SystemData) -> System[Mou]:
        """
        将 SystemData 反序列化为 System 对象。
        处理虚拟 IO Block 到 expose 方法的转换。
        """
        system = System(backend=self.backend_cls, name=data.name)

        # 临时存储 IO Block 的信息，用于后续处理连接
        # set of names
        virtual_inputs = set()
        virtual_outputs = set()

        # 1. 第一遍扫描：创建所有 Block
        for blk_data in data.blocks:
            if blk_data.type_id == IO_TYPE_INPUT:
                virtual_inputs.add(blk_data.name)
                continue  # 跳过实例化

            if blk_data.type_id == IO_TYPE_OUTPUT:
                virtual_outputs.add(blk_data.name)
                continue  # 跳过实例化

            # 正常 Block 实例化
            try:
                # 从注册表获取类
                block_cls = global_registry.get_block_class(blk_data.type_id)

                # 恢复 Config (利用 Pydantic)
                ConfigClass = block_cls.Config
                config = ConfigClass(**blk_data.config)

                # 实例化 Block
                # 注意：这里假设 Block 的 __init__ 签名是标准的
                # 如果有特殊参数，可能需要工厂模式，但基于你的设计，config 包含了大部分参数
                # 而 backend 是 System 注入的
                block_instance = block_instance = block_cls(
                    backend=self.backend_cls,
                    name=blk_data.name,
                    # 注意：你的 Block __init__ 接受的是解包的参数还是 config 对象？
                    # 如果你的 __init__ 是 def __init__(..., config: Config):
                    config=config,
                    # 如果你的 __init__ 是 def __init__(..., **kwargs):
                    # 则需要: **blk_data.config
                )

                system.add_block(block_instance)

            except Exception as e:
                raise RuntimeError(
                    f"Failed to load block '{blk_data.name}' ({blk_data.type_id}): {e}"
                )

        # 2. 第二遍扫描：建立连接并处理 IO 暴露
        for conn in data.connections:
            is_src_virtual = conn.src_block in virtual_inputs
            is_tgt_virtual = conn.tgt_block in virtual_outputs

            if is_src_virtual and is_tgt_virtual:
                # 直接把 Input 连到 Output (透传)，System 可能需要特殊处理，这里暂时抛错或跳过
                print(
                    f"Warning: Direct pass-through from {conn.src_block} to {conn.tgt_block} not fully supported."
                )
                continue

            if is_src_virtual:
                # 这是一个 System Input -> Internal Block 的连接
                # 语义：暴露 Internal Block 的输入端口
                # conn.src_block 就是 System Input 的名字 (alias)
                # conn.tgt_port 就是内部端口名
                system.expose_input(
                    internal_block_name=conn.tgt_block,
                    internal_port_name=conn.tgt_port,
                    alias=conn.src_block,  # 使用虚拟 Block 的名字作为系统端口名
                )

            elif is_tgt_virtual:
                # 这是一个 Internal Block -> System Output 的连接
                # 语义：暴露 Internal Block 的输出端口
                system.expose_output(
                    internal_block_name=conn.src_block,
                    internal_port_name=conn.src_port,
                    alias=conn.tgt_block,
                )

            else:
                # 普通连接
                system.connect(
                    src=f"{conn.src_block}.{conn.src_port}",
                    tgt=f"{conn.tgt_block}.{conn.tgt_port}",
                )

        return system
