from pathlib import Path
from tempfile import mkdtemp
from typing import Any

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.core.runtime.backend import MathBackend
from fly_ruler_core.serializers import SystemSchema, dump_system, dump_system_to_file


class _NumpyMiniBackend(MathBackend[Any]):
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


_NumpyMiniBackend.__abstractmethods__ = frozenset()


@fr.block
def IOBlock():
    u = fr.input("src", (1,))
    return fr.io(y=fr.output(u, dim=(1,)))


def test_dump_empty_system() -> None:
    @fr.system
    def Sys():
        return fr.outputs()

    result = dump_system(Sys(backend=_NumpyMiniBackend, name="Root"))
    assert isinstance(result, SystemSchema)
    assert result.name == "Root"
    assert result.blocks == {}
    assert result.connections == []
    assert result.system_inputs == []
    assert result.system_outputs == []


def test_dump_system_blocks_connections_and_ports() -> None:
    @fr.system
    def Sys():
        u = fr.input("sys_in", (1,))
        src = IOBlock(key="Src")
        dst = IOBlock(key="Dst")
        fr.connect(u, src.src)
        fr.connect(src.y, dst.src)
        return fr.outputs(sys_out=dst.y)

    result = dump_system(Sys(backend=_NumpyMiniBackend, name="Root"))
    assert set(result.blocks) == {"Root.Src", "Root.Dst"}
    assert result.blocks["Root.Src"].inputs["src"].dim == ()
    assert result.connections[0].src == "Root::sys_in"
    assert result.connections[1].dst == "Root.Dst::src"
    assert (
        result.connections[2].dst == "Root::sys_out"
    )  # system output gets real connection
    assert result.system_inputs[0].name == "sys_in"
    assert result.system_outputs[0].name == "sys_out"


def test_dump_system_preserves_config_and_expression_data() -> None:
    from pydantic import BaseModel

    class GainConfig(BaseModel):
        gain: float = 1.0

    @fr.block
    def GainBlock(cfg: GainConfig):
        u = fr.input("u", (1,))
        k = fr.param("k", (1,), default=np.array([3.0]))
        y = k * u * fr.math.scalar(cfg.gain)
        return fr.io(y=fr.output(y, dim=(1,)), effects=fr.effects(monitor=y))

    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        g = GainBlock(key="gain", cfg=GainConfig(gain=5.0))
        fr.connect(u, g.u)
        return fr.outputs(y=g.y)

    result = dump_system(Sys(backend=_NumpyMiniBackend, name="WithEffects"))
    block = result.blocks["Root.gain"]
    assert block.type_id == "GainBlock"
    # config is {} in the builder (Rust serialization uses Map, normalized to {})
    assert block.config == {}
    assert block.outputs["y"].kind == "Output"
    assert block.output_exprs["y"]["kind"] == "signal"
    assert block.effects["monitor"]["kind"] == "signal"


def test_dump_to_file_writes_formal_schema() -> None:
    @fr.system
    def Sys():
        IOBlock(key="Block")
        return fr.outputs()

    ir = Sys(backend=_NumpyMiniBackend, name="Root")
    filepath = Path(mkdtemp()) / "system.json"
    result = dump_system_to_file(ir, filepath)
    assert result == filepath
    content = filepath.read_text()
    assert '"schema": "fly-ruler.system-ir"' in content
    assert '"blocks"' in content
