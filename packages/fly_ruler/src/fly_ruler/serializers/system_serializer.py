from typing import Type, Any, Generic

from fly_ruler.core import System, MathBackend, Mou
from fly_ruler.blocks.registry import global_registry

from fly_ruler.blocks.io import SystemInput, SystemOutput, IOConfig

from .schema import SystemData, BlockInstanceData, ConnectionData


class SystemSerializer(Generic[Mou]):
    def __init__(self, backend_cls: Type[MathBackend]):
        self.backend_cls = backend_cls

    def dump(
        self, system: System[Mou], ui_metadata: dict[str, Any] | None = None
    ) -> SystemData:
        ui_metadata = ui_metadata or {}
        blocks_data = []
        connections_data = []

        # 1. 普通 Subsystems
        for name, block in system.subsystems.items():
            type_id = block.__class__.__name__
            # 这里调用 model_dump 并处理 numpy 转换 (得益于之前的 field_serializer)
            config_dict = block.config.model_dump()

            blocks_data.append(
                BlockInstanceData(
                    name=name,
                    type_id=type_id,
                    config=config_dict,
                    ui_data=ui_metadata.get(name, {}),
                )
            )

        # 2. Connections
        for conn in system.connections:
            connections_data.append(
                ConnectionData(
                    src_block=conn.src_block,
                    src_port=conn.src_port,
                    tgt_block=conn.tgt_block,
                    tgt_port=conn.tgt_port,
                )
            )

        # 3. Input Map -> SystemInput Block Data
        # 我们使用真实的 SystemInput 类名作为 type_id
        input_type_id = SystemInput.__name__

        for sys_port, (int_blk, int_port) in system.input_map.items():
            # 从 System 记录的 PortSpec 恢复 Config (shape, unit)
            spec = system.inputs[sys_port]
            config = IOConfig(shape=spec.shape, unit=spec.unit)

            blocks_data.append(
                BlockInstanceData(
                    name=sys_port,  # Block 名字即端口名
                    type_id=input_type_id,
                    config=config.model_dump(),
                    ui_data=ui_metadata.get(sys_port, {}),
                )
            )

            # 虚拟连接: SystemInput.out -> Internal.port
            connections_data.append(
                ConnectionData(
                    src_block=sys_port,
                    src_port="out",
                    tgt_block=int_blk,
                    tgt_port=int_port,
                )
            )

        # 4. Output Map -> SystemOutput Block Data
        output_type_id = SystemOutput.__name__

        for sys_port, (int_blk, int_port) in system.output_map.items():
            spec = system.outputs[sys_port]
            config = IOConfig(shape=spec.shape, unit=spec.unit)

            blocks_data.append(
                BlockInstanceData(
                    name=sys_port,
                    type_id=output_type_id,
                    config=config.model_dump(),
                    ui_data=ui_metadata.get(sys_port, {}),
                )
            )

            # 虚拟连接: Internal.port -> SystemOutput.in
            connections_data.append(
                ConnectionData(
                    src_block=int_blk,
                    src_port=int_port,
                    tgt_block=sys_port,
                    tgt_port="in",
                )
            )

        return SystemData(
            name=system.name, blocks=blocks_data, connections=connections_data
        )

    def load(self, data: SystemData) -> System[Mou]:
        system = System(backend=self.backend_cls, name=data.name)

        # 用于追踪哪些 Block 是虚拟的 IO 节点
        virtual_io_nodes = set()

        # 1. 创建 Block 实例
        for blk_data in data.blocks:
            try:
                block_cls = global_registry.get_block_class(blk_data.type_id)

                # Check: 如果是 IO 类，不添加到 subsystems，而是标记起来
                if issubclass(block_cls, (SystemInput, SystemOutput)):
                    virtual_io_nodes.add(blk_data.name)
                    # 我们不需要实例化它，也不需要添加到 system.subsystems
                    # 但我们需要它的信息来辅助连接处理吗？
                    # 其实连接处理时只需要知道它是 Input 还是 Output
                    # 不过，SystemInput 带有 shape 配置，我们需要把它传给 expose_input 吗？
                    # 实际上 expose_input 会从 target block 推断 shape，
                    # 但如果我们想做强校验，可以实例化 config 看看。
                    # 这里简化处理：只标记名字。
                    continue

                # 普通 Block 实例化
                ConfigClass = block_cls.Config
                config = ConfigClass(**blk_data.config)
                block_instance = block_cls(
                    backend=self.backend_cls, name=blk_data.name, config=config
                )
                system.add_block(block_instance)

            except Exception as e:
                raise RuntimeError(f"Failed to load block '{blk_data.name}': {e}")

        # 2. 处理连接
        for conn in data.connections:
            # 判断源和目标是否为虚拟节点
            # 注意：这里需要通过名字去 catalog 或上面记录的 virtual_io_nodes 查
            # 更稳妥的方法是：我们在 load block 阶段如果不实例化，后面就丢失了 type 信息
            # 所以我们可以临时存一下 type_id
            pass

        # 修正逻辑：我们需要在 loop 2 中知道节点的类型
        # 让我们优化一下 load 逻辑：

        # 预加载所有 block 的 type 信息
        block_types = {b.name: b.type_id for b in data.blocks}

        for conn in data.connections:
            src_type = block_types.get(conn.src_block)
            tgt_type = block_types.get(conn.tgt_block)

            # 假设我们能通过 type_id 拿到类
            src_cls = global_registry.get_block_class(src_type) if src_type else None
            tgt_cls = global_registry.get_block_class(tgt_type) if tgt_type else None

            is_src_sys_input = src_cls and issubclass(src_cls, SystemInput)
            is_tgt_sys_output = tgt_cls and issubclass(tgt_cls, SystemOutput)

            if is_src_sys_input and is_tgt_sys_output:
                # 直连 Pass-through
                continue

            if is_src_sys_input:
                # SystemInput (Name=Alias) -> InternalBlock
                system.expose_input(
                    internal_block_name=conn.tgt_block,
                    internal_port_name=conn.tgt_port,
                    alias=conn.src_block,
                )
            elif is_tgt_sys_output:
                # InternalBlock -> SystemOutput (Name=Alias)
                system.expose_output(
                    internal_block_name=conn.src_block,
                    internal_port_name=conn.src_port,
                    alias=conn.tgt_block,
                )
            else:
                # 普通连接
                system.connect(
                    f"{conn.src_block}.{conn.src_port}",
                    f"{conn.tgt_block}.{conn.tgt_port}",
                )

        return system
