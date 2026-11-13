from __future__ import annotations

from pathlib import Path
from typing import cast

import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core import runtime, targets
from fly_ruler_core.api.types import ModelDeclaration
from fly_ruler_core.runtime.instance import RuntimeInstance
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
        left = Plant("left")
        right = Plant("right")
        fr.export(left=left.state_out, right=right.state_out)

    model_program = compilation.prepare(
        cast(ModelDeclaration, System.build("Root")),
    )
    model_target = compilation.compile(model_program, target=targets.casadi)
    model: RuntimeInstance = runtime.bind(model_target)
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

    standalone = Loader(tmp_path)
    np.testing.assert_array_equal(standalone.get_x("Root.left::x"), [[1.0, 1.5]])
    np.testing.assert_array_equal(standalone.get_x("right.x"), [[2.0, 2.5]])
    np.testing.assert_array_equal(standalone.get_u("Root::command"), [[3.0]])
    assert standalone.info("x", "Root.left::x") == model.x.info("Root.left::x")
