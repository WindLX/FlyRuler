"""
最简单的拓扑结构测试
"""

from fly_ruler_core import (
    Block,
    BlockConfig,
    BlockDefinition,
    System,
)


class SimpleBlockConfig(BlockConfig):
    """简单 Block 的配置"""

    param_value: float = 1.0


class SimpleBlock(Block[SimpleBlockConfig]):
    """简单的 Block，仅定义拓扑，不实现计算逻辑"""

    Config = SimpleBlockConfig

    @classmethod
    def define(cls, config: SimpleBlockConfig) -> BlockDefinition:
        """定义 Block 的输入、输出和参数"""
        return (
            BlockDefinition()
            .declare_input("u", dim=(1,), desc="Input signal")
            .declare_output("y", dim=(1,), desc="Output signal")
            .declare_param("k", dim=(1,), default=config.param_value, desc="Gain")
        )


class GainBlock(Block[BlockConfig]):
    """增益 Block"""

    Config = BlockConfig

    @classmethod
    def define(cls, config: BlockConfig) -> BlockDefinition:
        return (
            BlockDefinition()
            .declare_input("u", dim=(1,), desc="Input signal")
            .declare_output("y", dim=(1,), desc="Output signal")
            .declare_param("gain", dim=(1,), default=2.0, desc="Gain value")
        )


class SinkBlock(Block[BlockConfig]):
    """汇聚 Block（只有输入，没有输出）"""

    Config = BlockConfig

    @classmethod
    def define(cls, config: BlockConfig) -> BlockDefinition:
        return BlockDefinition().declare_input("u", dim=(1,), desc="Input signal")


def test_simple_topology():
    """测试简单的拓扑结构构建"""

    print("=" * 60)
    print("开始构建简单拓扑结构...")
    print("=" * 60)

    # 1. 创建根系统
    root = System(name="root")
    print(f"✓ 创建根系统: {root.id}")

    # 2. 添加简单 Block
    simple_block = root.add_block(
        SimpleBlock,
        name="simple",
        config=SimpleBlockConfig(param_value=1.5),
    )
    print(f"✓ 添加 SimpleBlock: id={simple_block.block_id}, name={simple_block.name}")
    print(f"  - 输入: {list(simple_block.inputs.keys())}")
    print(f"  - 输出: {list(simple_block.outputs.keys())}")
    print(f"  - 参数: {list(simple_block.params.keys())}")

    # 3. 添加增益 Block
    gain_block = root.add_block(
        GainBlock,
        name="gain",
        config=BlockConfig(),
    )
    print(f"✓ 添加 GainBlock: id={gain_block.block_id}, name={gain_block.name}")
    print(f"  - 输入: {list(gain_block.inputs.keys())}")
    print(f"  - 输出: {list(gain_block.outputs.keys())}")
    print(f"  - 参数: {list(gain_block.params.keys())}")

    # 4. 添加汇聚 Block
    sink_block = root.add_block(
        SinkBlock,
        name="sink",
        config=BlockConfig(),
    )
    print(f"✓ 添加 SinkBlock: id={sink_block.block_id}, name={sink_block.name}")
    print(f"  - 输入: {list(sink_block.inputs.keys())}")

    # 5. 测试端口访问
    print("\n" + "=" * 60)
    print("测试端口访问...")
    print("=" * 60)

    simple_output = simple_block.u  # 访问输入端口 'u'
    print(f"✓ simple_block.u: {simple_output}")

    gain_input = gain_block.u  # 访问输入端口 'u'
    gain_output = gain_block.y  # 访问输出端口 'y'
    print(f"✓ gain_block.u: {gain_input}")
    print(f"✓ gain_block.y: {gain_output}")

    sink_input = sink_block.u  # 访问输入端口 'u'
    print(f"✓ sink_block.u: {sink_input}")

    # 6. 测试连接
    print("\n" + "=" * 60)
    print("测试拓扑连接...")
    print("=" * 60)

    # 连接: simple.y -> gain.u
    print("连接: simple.y -> gain.u")
    simple_y = simple_block.y
    root.connect(simple_y, gain_input)
    print("✓ 连接成功")

    # 连接: gain.y -> sink.u
    print("连接: gain.y -> sink.u")
    root.connect(gain_output, sink_input)
    print("✓ 连接成功")

    # 7. 创建子系统
    print("\n" + "=" * 60)
    print("测试分层拓扑...")
    print("=" * 60)

    subsys = root.add_subsystem("subsystem1")
    print(f"✓ 创建子系统: {subsys.id}")

    # 在子系统中添加 Block
    sub_block = subsys.add_block(
        SimpleBlock,
        name="sub_simple",
        config=SimpleBlockConfig(),
    )
    print(f"✓ 在子系统中添加 SimpleBlock: {sub_block.block_id}")

    # 测试访问子系统
    accessed_subsys = root.subsystem1
    print(f"✓ 通过属性访问子系统: {accessed_subsys.id}")

    accessed_block = root.subsystem1.sub_simple
    print(f"✓ 通过链式属性访问子系统中的 Block: {accessed_block.block_id}")

    print("\n" + "=" * 60)
    print("✓ 所有测试通过！拓扑结构构建成功")
    print("=" * 60)


if __name__ == "__main__":
    test_simple_topology()
