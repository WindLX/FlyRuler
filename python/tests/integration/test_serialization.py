from pathlib import Path
from tempfile import mkdtemp
from typing import Any

import fly_ruler_core as fr
import numpy as np


class _NumpyMiniBackend:
    @staticmethod
    def vector(data: Any) -> np.ndarray:
        return np.asarray(data).flatten()

    @staticmethod
    def scalar(value: float) -> np.ndarray:
        return np.asarray([value], dtype=float)

    @staticmethod
    def matrix(data: Any) -> np.ndarray:
        return np.asarray(data, dtype=float)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> np.ndarray:
        return np.zeros(shape)


@fr.block
def IOBlock():
    u = fr.input("src", (1,))
    fr.output("y", u)


def test_dump_empty_system() -> None:
    @fr.system
    def Sys():
        fr.export()

    result = fr.dump_system(Sys(name="Root"))
    assert isinstance(result, dict)
    assert result["name"] == "Root"
    assert result["blocks"] == {}
    assert result["connections"] == []
    assert result["system_inputs"] == []
    assert result["system_outputs"] == []


def test_dump_system_blocks_connections_and_ports() -> None:
    @fr.system
    def Sys():
        u = fr.input("sys_in", (1,))
        src = IOBlock(name="Src")
        dst = IOBlock(name="Dst")
        fr.connect(u, src.src)
        fr.connect(src.y, dst.src)
        fr.export(sys_out=dst.y)

    result = fr.dump_system(Sys(name="Root"))
    assert set(result["blocks"]) == {"Root.Src", "Root.Dst"}
    assert result["blocks"]["Root.Src"]["inputs"]["src"]["dim"] == [1]
    assert result["connections"][0]["src"] == "Root::sys_in"
    assert result["connections"][1]["dst"] == "Root.Dst::src"
    assert (
        result["connections"][2]["dst"] == "Root::sys_out"
    )  # system output gets real connection
    assert result["system_inputs"][0]["name"] == "sys_in"
    assert result["system_outputs"][0]["name"] == "sys_out"


def test_dump_system_preserves_config_and_expression_data() -> None:
    from pydantic import BaseModel

    class GainConfig(BaseModel):
        gain: float = 1.0

    @fr.block
    def GainBlock(cfg: GainConfig):
        u = fr.input("u", (1,))
        k = fr.param("k", default=np.array([3.0]))
        y = k * u * fr.math.scalar(cfg.gain)
        fr.output("y", y)
        fr.effects(monitor=y)

    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        g = GainBlock(name="gain", cfg=GainConfig(gain=5.0))
        fr.connect(u, g.u)
        fr.export(y=g.y)

    result = fr.dump_system(Sys(name="WithEffects"))
    block = result["blocks"]["Root.gain"]
    assert block["type_id"] == "GainBlock"
    # config is {} in the builder (Rust serialization uses Map, normalized to {})
    assert block["config"] == {}
    assert block["outputs"]["y"]["kind"] == "output"
    assert block["output_exprs"] == {}
    assert block["effects"] == {}

    full = fr.dump_system(Sys(name="WithEffects"), include_exprs=True)
    full_block = full["blocks"]["Root.gain"]
    assert full_block["output_exprs"]["y"]["kind"] == "signal"
    assert full_block["effects"]["monitor"]["kind"] == "signal"


def test_dump_to_file_writes_formal_schema() -> None:
    @fr.system
    def Sys():
        IOBlock(name="Block")
        fr.export()

    ir = Sys(name="Root")
    filepath = Path(mkdtemp()) / "system.json"
    result = fr.dump_system_to_file(ir, filepath)
    assert result == filepath
    content = filepath.read_text()
    assert '"schema": "fly-ruler.system-ir"' in content
    assert '"blocks"' in content


def test_dump_system_external_payload_default_and_inline_override() -> None:
    @fr.block
    def LargeDefaults():
        fr.param("big", default=np.arange(2000.0))

    @fr.system
    def Sys():
        LargeDefaults(name="block")
        fr.export()

    builder = Sys(name="Root")
    light = fr.dump_system(builder)
    inline = fr.dump_system(builder, payloads="inline")

    light_default = light["blocks"]["Root.block"]["params"]["big"]["default_value"]
    assert light_default["__flyruler_payload__"] == "external_array"
    assert light_default["shape"] == [2000]

    inline_default = inline["blocks"]["Root.block"]["params"]["big"]["default_value"]
    assert inline_default[:4] == [0.0, 1.0, 2.0, 3.0]
    assert len(inline_default) == 2000
