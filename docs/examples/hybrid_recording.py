"""Compile one hybrid model on three backends, record it, and read it back.

Run with ``python docs/examples/hybrid_recording.py --output <dir>``. The
script compiles the same declaration for NumPy, CasADi and CPU JAX, checks ten
steps against a hand-derived recurrence, records each step to Parquet, and
reads the file back with the Loader.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.runtime.record import (
    Loader,
    Recorder,
)

DT = 0.1
STEPS = 10
TOLERANCE = 1.0e-12


# #region plant
@fr.block
def Plant() -> None:
    """A scalar continuous state and a discrete running sum."""
    x = fr.state("x", (1,))
    xd = fr.dstate("xd", (1,))
    u = fr.input("u", (1,))
    gain = fr.param("gain", default=[2.0])

    fr.dynamics({x: -x + gain * u})
    fr.next_step({xd: xd + u})
    fr.output("position", x)
    fr.output("sample_sum", xd)


# #endregion


# #region system
@fr.system
def System() -> None:
    u = fr.input("u", (1,))
    plant = Plant(name="plant")
    u >> plant.u
    fr.export(position=plant.position, sample_sum=plant.sample_sum)


# #endregion


def run_backend[ArrayT](
    name: str,
    backend: fr.Backend[ArrayT],
    output_root: Path,
) -> None:
    """Compile, step, validate, record, and read one backend run."""
    backend_dir = output_root / name
    artifact_dir = backend_dir / "artifacts"
    recording_dir = backend_dir / "recording"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    recording_dir.mkdir(parents=True, exist_ok=True)

    builder = cast(fr.PyIrBuilder, System(name="Root"))

    # #region compile
    model = fr.Compiler(
        fr.CompilerSpec(
            backend=backend,
            integrator="euler",
            dt=DT,
            artifact_dir=artifact_dir,
            cache_policy="rebuild",
        )
    ).compile(builder)

    # #endregion
    if model.artifact is None:
        raise RuntimeError("compilation did not produce an artifact")

    # #region state
    x = model.x.build({"Root.plant::x": [1.0]})
    xd = model.xd.build({"Root.plant::xd": [0.0]})
    u = model.u.build({"Root::u": [1.0]})
    p = model.p.default()
    recorder = Recorder(model, output_dir=recording_dir)

    # #endregion
    sample_numbers = np.arange(1, STEPS + 1, dtype=float)
    expected_x = 2.0 - 0.9**sample_numbers
    expected_xd = sample_numbers
    expected_sample_sum = sample_numbers - 1.0

    for step in range(STEPS):
        # #region step
        x, xd, y, _effects = model.discrete_fn(step * DT, x, xd, u, p)
        x_record = backend.runtime.to_numpy(x)
        xd_record = backend.runtime.to_numpy(xd)
        y_record = backend.runtime.to_numpy(y)
        x_values = model.x.read(x_record, by="path")
        xd_values = model.xd.read(xd_record, by="path")
        y_values = model.y.read(y_record, by="path")

        # #endregion
        np.testing.assert_allclose(
            x_values["Root.plant::x"].reshape(-1),
            [expected_x[step]],
            atol=TOLERANCE,
            rtol=0.0,
        )
        np.testing.assert_allclose(
            xd_values["Root.plant::xd"].reshape(-1),
            [expected_xd[step]],
            atol=TOLERANCE,
            rtol=0.0,
        )
        np.testing.assert_allclose(
            y_values["Root::position"].reshape(-1),
            [expected_x[step]],
            atol=TOLERANCE,
            rtol=0.0,
        )
        np.testing.assert_allclose(
            y_values["Root::sample_sum"].reshape(-1),
            [expected_sample_sum[step]],
            atol=TOLERANCE,
            rtol=0.0,
        )

        # #region record
        recorder.record(
            step=step + 1,
            time=(step + 1) * DT,
            x=x_record,
            xd=xd_record,
            y=y_record,
            u=backend.runtime.to_numpy(u),
        )

        # #endregion

    # #region load
    recorder.save("hybrid_recording")
    loader = Loader(recording_dir, filename="hybrid_recording", model=model)

    loaded_x = loader.get_x("Root.plant::x").reshape(-1)
    loaded_xd = loader.get_xd("Root.plant::xd").reshape(-1)
    loaded_position = loader.get_y("Root::position").reshape(-1)
    loaded_sample_sum = loader.get_y("Root::sample_sum").reshape(-1)
    loaded_times = loader.get_dataframe()["time"].to_numpy()

    # #endregion
    np.testing.assert_allclose(loaded_x, expected_x, atol=TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(loaded_xd, expected_xd, atol=TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(loaded_position, expected_x, atol=TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(
        loaded_sample_sum, expected_sample_sum, atol=TOLERANCE, rtol=0.0
    )
    np.testing.assert_allclose(
        loaded_times, sample_numbers * DT, atol=TOLERANCE, rtol=0.0
    )

    print(f"{name} artifact: {model.artifact.path}")
    print(f"{name} recording: {recording_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("results/hybrid_recording"),
        help="directory for backend artifacts and Parquet recordings",
    )
    args = parser.parse_args()

    fr.configure_jax_runtime(
        fr.JaxRuntimePolicy(
            platforms=("cpu",),
            preallocate=False,
            enable_x64=True,
        )
    )

    run_backend("numpy", fr.backends.numpy, args.output)
    run_backend("casadi", fr.backends.casadi, args.output)
    run_backend("jax", fr.backends.jax, args.output)


if __name__ == "__main__":
    main()
