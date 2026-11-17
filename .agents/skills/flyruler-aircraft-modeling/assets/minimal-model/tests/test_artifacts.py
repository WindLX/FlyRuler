"""当前产物搬迁恢复与真实 Graph 服务，不检查历史协议。"""

import json
from pathlib import Path
from urllib.request import urlopen

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.runtime import graph

from __MODEL_PACKAGE__ import AircraftConfig, AircraftSystem, init


def test_relocated_model_executes_and_graph_serves(tmp_path: Path) -> None:
    program = fr.compiler.prepare(
        AircraftSystem.build("Root", AircraftConfig()),
        settings=fr.ModelSettings(dt=0.02),
    )
    original = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
    saved = fr.artifacts.save(program, output_dir=tmp_path / "saved")
    moved = tmp_path / "moved"
    saved.rename(moved)
    restored = fr.runtime.bind(
        fr.compiler.compile(fr.artifacts.read_program(moved), target=fr.targets.numpy)
    )
    for model in (original, restored):
        x, xd, u, p = init(model)
        result = model.discrete_fn(0.0, x, xd, u, p)
        np.testing.assert_allclose(
            model.to_numpy(
                model.x.read(result.x_next, by="path")["Root.eom::vel_body"]
            )[2],
            0.196133,
            atol=1e-10,
        )
    with (
        graph.start(moved, port=0, open_browser=False) as server,
        urlopen(server.url.rstrip("/") + "/api/system", timeout=10) as response,
    ):
        assert response.status == 200
        topology = json.load(response)
        assert "Root.propulsion" in topology["blocks"]
