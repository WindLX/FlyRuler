from __future__ import annotations

from pathlib import Path
from typing import cast

import fly_ruler_core as fr
import numpy as np

from fly_ruler_std.runtime.record import Loader, Recorder


def test_recorder_loader_roundtrip_resolves_canonical_and_duplicate_paths(
    tmp_path: Path,
) -> None:
    @fr.block
    def Plant() -> None:
        state = fr.state("x", (2,))
        fr.dynamics({state: -state})
        fr.output("state_out", state)

    @fr.system
    def System() -> None:
        fr.input("command", (1,))
        left = Plant(name="left")
        right = Plant(name="right")
        fr.export(left=left.state_out, right=right.state_out)

    model: fr.CompiledModel = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        cast(fr.PyIrBuilder, System(name="Root"))
    )
    x = model.x.build({"Root.left::x": [1.0, 1.5], "Root.right::x": [2.0, 2.5]})
    u = model.u.build({"Root::command": [3.0]})
    recorder = Recorder(model, tmp_path)
    recorder.record(step=0, time=0.0, x=x, u=u)
    recorder.save()

    loader = Loader(tmp_path, model=model)
    np.testing.assert_array_equal(loader.get_x("Root.left::x"), [[1.0, 1.5]])
    np.testing.assert_array_equal(loader.get_x("Root.right::x"), [[2.0, 2.5]])
    np.testing.assert_array_equal(loader.get_x("left.x"), [[1.0, 1.5]])
    np.testing.assert_array_equal(loader.get_x("right.x"), [[2.0, 2.5]])
    np.testing.assert_array_equal(loader.get_x("Root.left::x", index=1), [1.5])
    np.testing.assert_array_equal(loader.get_u("Root::command"), [[3.0]])
    np.testing.assert_array_equal(loader.get_u("command"), [[3.0]])
