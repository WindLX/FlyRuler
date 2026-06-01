import json

from fly_ruler_core.serializers.schema import (
    SCHEMA_NAME,
    BlockSchema,
    ConnectionSchema,
    PortSchema,
    ResourceSchema,
    SystemSchema,
)


def test_connection_schema() -> None:
    data = ConnectionSchema(src="Root.src::y", dst="Root.dst::u")
    assert data.model_dump() == {"src": "Root.src::y", "dst": "Root.dst::u"}


def test_block_schema_uses_interface_and_ir_fields() -> None:
    block = BlockSchema(
        key="gain",
        type_id="Gain",
        config={"gain": 2.0},
        interface={"inputs": {}, "outputs": {}, "states": {}},
        outputs={"y": {"kind": "signal", "path": "Root.gain::y"}},
        effects={"monitor": {"kind": "expr", "op": "mul"}},
    )

    assert block.key == "gain"
    assert block.interface["inputs"] == {}
    assert block.outputs["y"]["path"] == "Root.gain::y"


def test_system_schema_roundtrip_uses_formal_ir_shape() -> None:
    system = SystemSchema(
        name="Sys",
        blocks={
            "Root.gain": BlockSchema(
                key="gain",
                type_id="Gain",
                interface={"inputs": {}, "outputs": {}},
            )
        },
        connections=[ConnectionSchema(src="Root.in", dst="Root.gain::u")],
        system_inputs=[
            PortSchema(name="u", path="Root::u", dim=(1,), dtype="Float")
        ],
        system_outputs=[
            PortSchema(name="y", path="Root::y", dim=(1,), dtype="Float")
        ],
        resources={
            "Root::table": ResourceSchema(
                path="Root::table",
                name="table",
                kind="interpolator",
                data={"method": "linear"},
            )
        },
    )

    raw = json.loads(system.to_json())
    assert raw["schema"] == SCHEMA_NAME
    assert "blocks" in raw
    assert "Root.gain" in raw["blocks"]
    assert "system_inputs" in raw
    restored = SystemSchema.model_validate(raw)
    assert restored.blocks["Root.gain"].type_id == "Gain"
