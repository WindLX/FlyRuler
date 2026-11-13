from __future__ import annotations

import asyncio
from pathlib import Path

import numpy as np
import pytest
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.runtime.batch import BatchModel
from fly_ruler_std.runtime.record import AsyncRecorder, Loader, Recorder


@pytest.fixture(params=[1, 2])
def batch_model(request: pytest.FixtureRequest, tmp_path: Path) -> BatchModel:
    @fr.block
    def Plant() -> None:
        x = fr.state("x", (2, 2), default=np.eye(2))
        u = fr.input("u", (2, 2))
        gain = fr.param("gain", default=2.0)
        fr.dynamics({x: u})
        fr.output("state_out", gain * x)
        fr.effect("matrix", x)

    @fr.system
    def System() -> None:
        command = fr.input("command", (2, 2))
        plant = Plant("plant")
        command >> plant.u
        fr.export(value=plant.state_out)

    compiler_settings = ModelSettings()
    compiler_context = OperationContext(store=tmp_path / "cache")
    model_program = compilation.prepare(
        System.build("Root"), settings=compiler_settings, context=compiler_context
    )
    model_target = compilation.compile(
        model_program,
        target=targets.NativeBatchTarget(batch_size=request.param),
        context=compiler_context,
    )
    return runtime.bind(model_target)


def test_batch_recorder_uses_own_metadata_and_roundtrips(
    batch_model: BatchModel, tmp_path: Path
) -> None:
    recorder = Recorder(batch_model, tmp_path)
    x = np.arange(batch_model.batch_size * 4, dtype=float).reshape(-1, 4)
    result = batch_model.continuous_fn(
        0.0, x, batch_model.xd.build(), batch_model.u.build(), batch_model.p.build()
    )
    recorder.record_batch(
        times=np.array([0.0]),
        x=x[:, None, :],
        y=result.y[:, None, :],
        effect=result.effects[:, None, :],
        p=batch_model.p.build(),
    )
    recorder.save("batch")
    loader = Loader(tmp_path, filename="batch", model=batch_model)
    assert batch_model.artifact is not None
    assert loader.compiled_model_info["target"] == "native_batch"
    assert loader.compiled_model_info["artifact_key"] == batch_model.artifact.key
    assert loader.compiled_model_info["batch_size"] == batch_model.batch_size
    for index in range(batch_model.batch_size):
        np.testing.assert_array_equal(
            loader.get_x("Root.plant::x", batch_id=index), x[index : index + 1]
        )
        np.testing.assert_array_equal(
            loader.get_y("Root::value", batch_id=index), 2 * x[index : index + 1]
        )
        np.testing.assert_array_equal(
            loader.get_effect("Root.plant::matrix", batch_id=index),
            x[index : index + 1],
        )
    assert "x:x[0,1]" in loader.columns


def test_batch_model_single_row_mapping_and_async_recording(
    batch_model: BatchModel, tmp_path: Path
) -> None:
    async def run() -> None:
        recorder = AsyncRecorder(batch_model, tmp_path)
        await recorder.record(step=0, time=0.0, x={}, p={}, batch_idx=0)
        await recorder.record(
            step=1,
            time=0.1,
            x={"Root.plant::x": [[1, 2], [3, 4]]},
            u={"Root::command": [[5, 6], [7, 8]]},
            y={"Root::value": [[9, 10], [11, 12]]},
            effect={"Root.plant::matrix": [[13, 14], [15, 16]]},
            batch_idx=0,
        )
        await recorder.save("mapped")
        await recorder.close()

    asyncio.run(run())
    loader = Loader(tmp_path, filename="mapped", model=batch_model)
    np.testing.assert_array_equal(
        loader.get_x("Root.plant::x"), [[1, 0, 0, 1], [1, 2, 3, 4]]
    )
    np.testing.assert_array_equal(
        loader.get_p("Root.plant::gain", time_range=(0.0, 0.0)), [[2]]
    )
    np.testing.assert_array_equal(
        loader.get_u("Root::command", time_range=(0.1, 0.1)), [[5, 6, 7, 8]]
    )
    np.testing.assert_array_equal(
        loader.get_y("Root::value", time_range=(0.1, 0.1)), [[9, 10, 11, 12]]
    )
    np.testing.assert_array_equal(
        loader.get_effect("Root.plant::matrix", time_range=(0.1, 0.1)),
        [[13, 14, 15, 16]],
    )
