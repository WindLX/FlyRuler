"""Rule-local start/end sampling, simultaneous commit and endpoint observations."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Literal

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.runtime.instance import RuntimeInstance


def sampling_source(sample_at: Literal["start", "end"] = "start") -> ModelDeclaration:
    @fr.block
    def SamplingPlant() -> None:
        u = fr.input("u", 1)
        x = fr.state("x", 1, default=[1.0])
        h = fr.dstate("h", 1, default=[2.0])
        z = fr.dstate("z", 1, default=[3.0])
        ticks = fr.dstate("ticks", 1, default=[0.0])
        fr.dynamics({x: h + z + u + fr.time()})
        fr.next_step({h: x + z + fr.time() + u}, sample_at=sample_at)
        fr.next_step({z: x + h + fr.time() + u})
        fr.next_step({ticks: ticks + 1.0})
        audit = x + 10 * h + 100 * z + fr.time() + u
        fr.output("audit", audit)
        fr.effect("audit", audit)

    @fr.system
    def SamplingSystem() -> None:
        u = fr.input("u", 1)
        plant = SamplingPlant("plant")
        u >> plant.u
        fr.export(audit=plant.audit)

    return SamplingSystem.build("Root")


def assert_mixed_step[ArrayT](model: RuntimeInstance[ArrayT]) -> None:
    """Independent exact integral, not a second implementation of RK."""
    x = model.x.build()
    xd = model.xd.build()
    u = model.u.build({"Root::u": [5.0]})
    result = model.discrete_fn(4.0, x, xd, u, model.p.build())
    # x1 = 1 + (2+3+5+4)*0.5 + 0.5**2/2; old h/z at every RK stage.
    np.testing.assert_allclose(model.to_numpy(result.x_next).reshape(-1), [8.125])
    expected = {"h": 13.0, "z": 19.625, "ticks": 1.0}
    for name, value in expected.items():
        np.testing.assert_allclose(
            model.to_numpy(result.xd_next)[model.xd[f"Root.plant::{name}"].slice],
            value,
        )
    # t1=4.5, u_n=5, x1=8.125, h0=2, z0=3: pre-commit observations.
    np.testing.assert_allclose(model.to_numpy(result.y), 337.625)
    np.testing.assert_allclose(model.to_numpy(result.effects), 337.625)
    np.testing.assert_allclose(model.to_numpy(xd).reshape(-1), [2.0, 0.0, 3.0])
    instant = model.continuous_fn(4.0, x, xd, u, model.p.build())
    # continuous_fn remains an instantaneous evaluation of ALL update rules.
    np.testing.assert_allclose(
        model.to_numpy(instant.xd_next)[model.xd["Root.plant::z"].slice], 12.0
    )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
@pytest.mark.parametrize("prune", [True, False])
def test_mixed_rules_and_observations(backend: str, prune: bool) -> None:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.5, integrator="rk4"),
        core.CompileOptions(prune_unused=prune),
        core.OperationContext(),
    )
    source = sampling_source()
    if backend == "numpy":
        assert_mixed_step(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.numpy,
                    options=compiler_options,
                    context=compiler_context,
                )
            )
        )
    elif backend == "casadi":
        assert_mixed_step(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.casadi,
                    options=compiler_options,
                    context=compiler_context,
                )
            )
        )
    elif backend == "jax":
        pytest.importorskip("jax")
        assert_mixed_step(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.jax,
                    options=compiler_options,
                    context=compiler_context,
                )
            )
        )


@pytest.mark.parametrize("sample_at", ["start", "end", None])
def test_memory_counterexample(sample_at: Literal["start", "end"] | None) -> None:
    @fr.block
    def MemoryPlant() -> None:
        x = fr.state("x", 1, default=[1.0])
        h = fr.dstate("h", 1, default=[0.0])
        fr.dynamics({x: h})
        if sample_at is None:
            fr.next_step({h: x})
        else:
            fr.next_step({h: x}, sample_at=sample_at)
        fr.output("y", x + h)

    @fr.system
    def System() -> None:
        plant = MemoryPlant("plant")
        fr.export(y=plant.y)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                System.build("Root"),
                settings=core.ModelSettings(dt=1.0, integrator="rk4"),
            ),
            target=targets.numpy,
        )
    )
    x, xd = model.x.build(), model.xd.build()
    trajectory = [float(x[0])]
    for step in range(3):
        x, xd, _, _ = model.discrete_fn(step, x, xd, model.u.build(), model.p.build())
        trajectory.append(float(x[0]))
    assert trajectory == ([1, 1, 2, 3] if sample_at == "start" else [1, 1, 2, 4])


def test_phase_metadata_round_trip_and_cache_identity(tmp_path: Path) -> None:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.5, integrator="rk4"),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    source = sampling_source()
    schema = source.ir._artifact_schema(include_exprs=True)
    assert (
        schema["blocks"]["Root.plant"]["next_step_sample_at"]["Root.plant::h"]
        == "start"
    )
    # Exercise persisted Rust plan and source on an actual cache hit.
    runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                source, settings=compiler_settings, context=compiler_context
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    cached = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                source, settings=compiler_settings, context=compiler_context
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert cached.artifact is not None and cached.artifact.cache_hit
    assert_mixed_step(cached)
    saved = core.artifacts.save(cached.target_program, output_dir=tmp_path / "saved")
    assert_mixed_step(runtime.bind(saved))
    # Change only a rule's phase. It must not reuse the original program.
    other = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                sampling_source("end"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert other.artifact is not None and not other.artifact.cache_hit
    assert other.artifact.key != cached.artifact.key


@pytest.fixture(scope="module")
def casadi_model() -> runtime.CasadiModel:
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                sampling_source(), settings=core.ModelSettings(dt=0.5, integrator="rk4")
            ),
            target=targets.casadi,
        )
    )


def test_native_and_saved_native(
    casadi_model: runtime.CasadiModel, tmp_path: Path
) -> None:
    compiler_context = core.OperationContext()
    model = runtime.bind(
        core.compiler.compile(
            casadi_model.program,
            target=targets.NativeTarget(),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=casadi_model.target_program.description.prune_unused
            ),
        )
    )
    assert_mixed_step(model)
    saved = core.artifacts.save(model.target_program, output_dir=tmp_path / "native")
    assert_mixed_step(runtime.bind(saved))


def test_native_batch(casadi_model: runtime.CasadiModel) -> None:
    model = runtime.bind(
        core.compiler.compile(
            casadi_model.program,
            target=targets.NativeBatchTarget(batch_size=2, num_threads=1),
            options=CompileOptions(
                prune_unused=casadi_model.target_program.description.prune_unused
            ),
        )
    )
    result = model.discrete_fn(
        4.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": [5.0]}),
        model.p.build(),
    )
    np.testing.assert_allclose(result.x_next, [[8.125], [8.125]])
    np.testing.assert_allclose(result.xd_next, [[13.0, 1.0, 19.625]] * 2)
    np.testing.assert_allclose(result.y, [[337.625]] * 2)
    np.testing.assert_allclose(result.effects, [[337.625]] * 2)


def test_invalid_phase_rejected() -> None:
    @fr.block
    def Invalid() -> None:
        d = fr.dstate("d", 1)
        fr.next_step({d: d}, sample_at="middle")  # type: ignore[arg-type]

    @fr.system
    def System() -> None:
        Invalid("invalid")

    with pytest.raises(ValueError, match="sample_at"):
        System.build("Root")


@pytest.mark.parametrize("backend", ["casadi", "jax"])
def test_saved_backend_preserves_rules(tmp_path: Path, backend: str) -> None:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.5, integrator="rk4"),
        core.CompileOptions(),
        core.OperationContext(),
    )
    source = sampling_source()
    if backend == "casadi":
        model_ca = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    source, settings=compiler_settings, context=compiler_context
                ),
                target=targets.casadi,
                options=compiler_options,
                context=compiler_context,
            )
        )
        saved = core.artifacts.save(
            model_ca.target_program, output_dir=tmp_path / "saved"
        )
        assert_mixed_step(runtime.bind(saved))
    elif backend == "jax":
        pytest.importorskip("jax")
        model_jax = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    source, settings=compiler_settings, context=compiler_context
                ),
                target=targets.jax,
                options=compiler_options,
                context=compiler_context,
            )
        )
        saved = core.artifacts.save(
            model_jax.target_program, output_dir=tmp_path / "saved"
        )
        assert_mixed_step(runtime.bind(saved))


@pytest.mark.parametrize("target", ["cpp", "px4"])
def test_export_executes_mixed_rules(
    casadi_model: runtime.CasadiModel, tmp_path: Path, target: str
) -> None:
    output = tmp_path / target
    compiler_context = core.OperationContext()
    if target == "cpp":
        core.projects.export(
            casadi_model.target_program,
            target=targets.CppTarget(project_name="sampling"),
            output_dir=output,
            context=compiler_context,
        )
        harness = output / "examples" / "smoke.cpp"
    else:
        core.projects.export(
            casadi_model.target_program,
            target=targets.Px4Target(module_name="sampling"),
            output_dir=output,
            context=compiler_context,
        )
        output = output / "src" / "modules" / "sampling"
        harness = output / "smoke.cpp"
    harness.write_text("""
#include "flyruler_model.hpp"
#include <iostream>
int main() {
    FlyRulerModel model;
    double x[] = {1}, xd[] = {2, 0, 3}, u[] = {5}, p[1] = {};
    double x1[1], d1[3], y[1], effects[1];
    model.discrete(4, x, xd, u, p, x1, d1, y, effects);
    std::cout << x1[0] << " " << d1[0] << " " << d1[1] << " " << d1[2]
              << " " << y[0] << " " << effects[0];
}
""")
    if target == "cpp":
        build = output / "build"
        subprocess.run(
            ["cmake", "-S", str(output), "-B", str(build)],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["cmake", "--build", str(build), "-j2"], check=True, capture_output=True
        )
        executable = build / "sampling_smoke"
    else:
        # Run the actual exported model wrapper and C kernel on the host,
        # without requiring a PX4 firmware checkout or flight hardware.
        generated = output / "generated"
        include = output / "third_party" / "casadi" / "include"
        obj = output / "combined.o"
        subprocess.run(
            [
                "cc",
                "-c",
                str(generated / "combined.c"),
                "-I",
                str(generated),
                "-I",
                str(include),
                "-o",
                str(obj),
            ],
            check=True,
            capture_output=True,
        )
        executable = output / "sampling_smoke"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                str(harness),
                str(output / "flyruler_model.cpp"),
                str(obj),
                "-I",
                str(output),
                "-I",
                str(generated),
                "-I",
                str(include),
                "-lm",
                "-o",
                str(executable),
            ],
            check=True,
            capture_output=True,
        )
    result = subprocess.run(
        [str(executable)], check=True, capture_output=True, text=True
    )
    np.testing.assert_allclose(
        np.fromstring(result.stdout, sep=" "), [8.125, 13, 1, 19.625, 337.625, 337.625]
    )


def test_phase_closures_exclude_other_updates_and_effects() -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(sampling_source()),
            target=targets.numpy,
        )
    )
    plan = model.program.plan
    assert plan.start_transition_slice.blocks[0].next_step == ["h"]
    assert plan.end_transition_slice.blocks[0].next_step == ["ticks", "z"]
    assert plan.start_transition_slice.blocks[0].effects == []
    assert plan.end_transition_slice.blocks[0].effects == []
    source = model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    start = source.split("def _sample_start_fn(", 1)[1].split("def constrain_fn(", 1)[0]
    assert "effects_bus" not in start
    assert "_start__phase2" in start
    assert "_final__phase2" not in start
    assert {entry.entry for entry in model.optimization.entries} >= {
        "start_transition",
        "end_transition",
    }


def test_jax_jit_preserves_simultaneous_commit() -> None:
    jax = pytest.importorskip("jax")
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                sampling_source(), settings=core.ModelSettings(dt=0.5, integrator="rk4")
            ),
            target=targets.jax,
        )
    )
    step = jax.jit(model.discrete_fn)
    result = step(
        4.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": [5.0]}),
        model.p.build(),
    )
    np.testing.assert_allclose(model.to_numpy(result.xd_next), [13, 1, 19.625])
    np.testing.assert_allclose(model.to_numpy(result.y), [337.625])


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_sample_closure_replays_nested_input_dependent_producer(backend: str) -> None:
    @fr.block
    def Plant() -> None:
        h = fr.input("h", 1)
        x = fr.state("x", 1, default=[1.0])
        fr.output("position", x)
        fr.dynamics({x: h})

    @fr.block
    def Producer() -> None:
        x = fr.input("x", 1)
        u = fr.input("u", 1)
        fr.output("value", x + u + fr.time())

    @fr.block
    def History(phase: Literal["start", "end"]) -> None:
        value = fr.input("value", 1)
        d = fr.dstate("d", 1, default=[2.0])
        fr.output("previous", d)
        fr.next_step({d: value}, sample_at=phase)

    @fr.system
    def Inner() -> None:
        u = fr.input("u", 1)
        plant = Plant("plant")
        producer = Producer("producer")
        start = History("start", "start")
        end = History("end", "end")
        plant.position >> producer.x
        u >> producer.u
        producer.value >> start.value
        producer.value >> end.value
        start.previous >> plant.h
        fr.export(position=plant.position, remembered=end.previous)

    @fr.system
    def System() -> None:
        u = fr.input("u", 1)
        inner = Inner("inner")
        u >> inner.u
        fr.export(position=inner.position, remembered=inner.remembered)

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.5, integrator="rk4"),
        core.CompileOptions(),
        core.OperationContext(),
    )
    source = System.build("Root")

    def check[ArrayT](model: RuntimeInstance[ArrayT]) -> None:
        result = model.discrete_fn(
            4.0,
            model.x.build(),
            model.xd.build(),
            model.u.build({"Root::u": [5.0]}),
            model.p.build(),
        )
        states = model.xd.read(result.xd_next, by="path")
        np.testing.assert_allclose(model.to_numpy(states["Root.inner.start::d"]), 10.0)
        np.testing.assert_allclose(model.to_numpy(states["Root.inner.end::d"]), 11.5)
        np.testing.assert_allclose(model.to_numpy(result.x_next), 2.0)
        np.testing.assert_allclose(model.to_numpy(result.y).reshape(-1), [2.0, 2.0])

    if backend == "numpy":
        check(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.numpy,
                    options=compiler_options,
                    context=compiler_context,
                )
            )
        )
    elif backend == "casadi":
        check(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.casadi,
                    options=compiler_options,
                    context=compiler_context,
                )
            )
        )
    elif backend == "jax":
        pytest.importorskip("jax")
        check(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.jax,
                    options=compiler_options,
                    context=compiler_context,
                )
            )
        )


def test_start_uses_unprojected_input_and_end_uses_projected_endpoint() -> None:
    @fr.block
    def Projected() -> None:
        x = fr.state("x", 1, default=[3.0])
        before = fr.dstate("before", 1)
        after = fr.dstate("after", 1)
        fr.dynamics({x: x * 0.0})
        fr.constrain({x: fr.math.clip(x, -1.0, 1.0)})
        fr.next_step({before: x}, sample_at="start")
        fr.next_step({after: x}, sample_at="end")
        fr.output("position", x)

    @fr.system
    def System() -> None:
        block = Projected("plant")
        fr.export(position=block.position)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(System.build("Root")),
            target=targets.numpy,
        )
    )
    result = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.build()
    )
    states = model.xd.read(result.xd_next, by="path")
    np.testing.assert_allclose(states["Root.plant::before"], [3.0])
    np.testing.assert_allclose(states["Root.plant::after"], [1.0])
    np.testing.assert_allclose(result.x_next, [1.0])
