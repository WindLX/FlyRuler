"""Rule-local start/end sampling, simultaneous commit and endpoint observations."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Literal

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.runtime.model import CompiledModel


def sampling_source(sample_at: Literal["start", "end"] = "start") -> fr.PyIrBuilder:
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
        fr.effects(audit=audit)

    @fr.system
    def SamplingSystem() -> None:
        u = fr.input("u", 1)
        plant = SamplingPlant("plant")
        u >> plant.u
        fr.export(audit=plant.audit)

    return SamplingSystem.build("Root")


def assert_mixed_step[ArrayT](model: CompiledModel[ArrayT]) -> None:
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


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax", "torch"])
@pytest.mark.parametrize("prune", [True, False])
def test_mixed_rules_and_observations(backend: str, prune: bool) -> None:
    compiler = fr.Compiler(
        fr.CompilerSpec(
            dt=0.5, integrator="rk4", cache_policy="off", prune_unused=prune
        )
    )
    source = sampling_source()
    if backend == "numpy":
        assert_mixed_step(compiler.compile(source, target=fr.targets.numpy))
    elif backend == "casadi":
        assert_mixed_step(compiler.compile(source, target=fr.targets.casadi))
    elif backend == "jax":
        pytest.importorskip("jax")
        assert_mixed_step(compiler.compile(source, target=fr.targets.jax))
    else:
        pytest.importorskip("torch")
        assert_mixed_step(
            compiler.compile(source, target=fr.targets.TorchTarget(dtype="float64"))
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

    model = fr.Compiler(
        fr.CompilerSpec(dt=1.0, integrator="rk4", cache_policy="off")
    ).compile(System.build("Root"), target=fr.targets.numpy)
    x, xd = model.x.build(), model.xd.build()
    trajectory = [float(x[0])]
    for step in range(3):
        x, xd, _, _ = model.discrete_fn(step, x, xd, model.u.build(), model.p.build())
        trajectory.append(float(x[0]))
    assert trajectory == ([1, 1, 2, 3] if sample_at == "start" else [1, 1, 2, 4])


def test_phase_metadata_round_trip_and_cache_identity(tmp_path: Path) -> None:
    compiler = fr.Compiler(
        fr.CompilerSpec(dt=0.5, integrator="rk4", artifact_dir=tmp_path / "cache")
    )
    source = sampling_source()
    schema = source._artifact_schema(include_exprs=True)
    assert (
        schema["blocks"]["Root.plant"]["next_step_sample_at"]["Root.plant::h"]
        == "start"
    )
    # Exercise persisted Rust plan and source on an actual cache hit.
    compiler.compile(source, target=fr.targets.numpy)
    cached = compiler.compile(source, target=fr.targets.numpy)
    assert cached.artifact is not None and cached.artifact.cache_hit
    assert_mixed_step(cached)
    saved = compiler.save(cached, output_dir=tmp_path / "saved")
    assert_mixed_step(fr.Compiler.load(saved.path, target=fr.targets.numpy))
    # Change only a rule's phase. It must not reuse the original program.
    other = compiler.compile(sampling_source("end"), target=fr.targets.numpy)
    assert other.artifact is not None and not other.artifact.cache_hit
    assert other.artifact.key != cached.artifact.key


@pytest.fixture(scope="module")
def casadi_model() -> fr.CasadiModel:
    return fr.Compiler(
        fr.CompilerSpec(dt=0.5, integrator="rk4", cache_policy="off")
    ).compile(sampling_source(), target=fr.targets.casadi)


def test_native_and_saved_native(casadi_model: fr.CasadiModel, tmp_path: Path) -> None:
    compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
    model = compiler.convert(casadi_model, target=fr.targets.NativeTarget())
    assert_mixed_step(model)
    saved = compiler.save(model, output_dir=tmp_path / "native")
    assert_mixed_step(fr.Compiler.load(saved.path, target=fr.targets.NativeTarget()))


def test_native_batch(casadi_model: fr.CasadiModel) -> None:
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).convert(
        casadi_model, target=fr.targets.NativeBatchTarget(batch_size=2, num_threads=1)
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


def test_torch_batch_and_gradient() -> None:
    pytest.importorskip("torch")
    model = (
        fr.Compiler(fr.CompilerSpec(dt=0.5, integrator="rk4", cache_policy="off"))
        .compile(sampling_source(), target=fr.targets.TorchTarget(dtype="float64"))
        .batched(batch_size=2)
    )
    x = model.x.build().requires_grad_()
    result = model.discrete_fn(
        4.0, x, model.xd.build(), model.u.build({"Root::u": [5.0]}), model.p.build()
    )
    np.testing.assert_allclose(
        model.to_numpy(result.xd_next), [[13.0, 1.0, 19.625]] * 2
    )
    result.xd_next.sum().backward()
    assert x.grad is not None
    np.testing.assert_allclose(model.to_numpy(x.grad), [[2.0], [2.0]])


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


@pytest.mark.parametrize("backend", ["casadi", "jax", "torch"])
def test_saved_backend_preserves_rules(tmp_path: Path, backend: str) -> None:
    compiler = fr.Compiler(
        fr.CompilerSpec(dt=0.5, integrator="rk4", cache_policy="off")
    )
    source = sampling_source()
    if backend == "casadi":
        model_ca = compiler.compile(source, target=fr.targets.casadi)
        saved = compiler.save(model_ca, output_dir=tmp_path / "saved")
        assert_mixed_step(fr.Compiler.load(saved.path, target=fr.targets.casadi))
    elif backend == "jax":
        pytest.importorskip("jax")
        model_jax = compiler.compile(source, target=fr.targets.jax)
        saved = compiler.save(model_jax, output_dir=tmp_path / "saved")
        assert_mixed_step(fr.Compiler.load(saved.path, target=fr.targets.jax))
    else:
        pytest.importorskip("torch")
        target = fr.targets.TorchTarget(dtype="float64")
        model_torch = compiler.compile(source, target=target)
        saved = compiler.save(model_torch, output_dir=tmp_path / "saved")
        assert_mixed_step(fr.Compiler.load(saved.path, target=target))


@pytest.mark.parametrize("target", ["cpp", "px4"])
def test_export_executes_mixed_rules(
    casadi_model: fr.CasadiModel, tmp_path: Path, target: str
) -> None:
    output = tmp_path / target
    compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
    if target == "cpp":
        compiler.export(
            casadi_model,
            target=fr.targets.CppTarget(project_name="sampling"),
            output_dir=output,
        )
        harness = output / "examples" / "smoke.cpp"
    else:
        compiler.export(
            casadi_model,
            target=fr.targets.Px4Target(module_name="sampling"),
            output_dir=output,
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
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        sampling_source(), target=fr.targets.numpy
    )
    plan = model.inspect.raw_plan
    assert plan.start_transition_slice.blocks[0].next_step == ["h"]
    assert plan.end_transition_slice.blocks[0].next_step == ["ticks", "z"]
    assert plan.start_transition_slice.blocks[0].effects == []
    assert plan.end_transition_slice.blocks[0].effects == []
    source = model.inspect.sources["numpy"]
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
    model = fr.Compiler(
        fr.CompilerSpec(dt=0.5, integrator="rk4", cache_policy="off")
    ).compile(sampling_source(), target=fr.targets.jax)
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


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax", "torch"])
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

    compiler = fr.Compiler(
        fr.CompilerSpec(dt=0.5, integrator="rk4", cache_policy="off")
    )
    source = System.build("Root")

    def check[ArrayT](model: CompiledModel[ArrayT]) -> None:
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
        check(compiler.compile(source, target=fr.targets.numpy))
    elif backend == "casadi":
        check(compiler.compile(source, target=fr.targets.casadi))
    elif backend == "jax":
        pytest.importorskip("jax")
        check(compiler.compile(source, target=fr.targets.jax))
    else:
        pytest.importorskip("torch")
        check(compiler.compile(source, target=fr.targets.TorchTarget(dtype="float64")))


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

    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        System.build("Root"), target=fr.targets.numpy
    )
    result = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.build()
    )
    states = model.xd.read(result.xd_next, by="path")
    np.testing.assert_allclose(states["Root.plant::before"], [3.0])
    np.testing.assert_allclose(states["Root.plant::after"], [1.0])
    np.testing.assert_allclose(result.x_next, [1.0])
