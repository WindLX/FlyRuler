"""subnormal策略的数值、线程隔离、资源部署与持久化合同。"""

import ctypes
import json
import os
import platform
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import artifacts, runtime, targets
from fly_ruler_core.codegen.options import CompileOptions

from .codegen.compiler_support import compile_c

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples/core/subnormal.py"
HEADER = (
    ROOT
    / "python/fly_ruler_core/codegen/casadi/templates/runtime"
    / "denormal_mode.hpp.jinja2"
)
MASK = 0x8040


@pytest.fixture(scope="module")
def fenv(tmp_path_factory):
    if platform.machine().lower() not in ("x86_64", "amd64"):
        pytest.skip("The first flush_to_zero adapter requires x86_64")
    directory = tmp_path_factory.mktemp("fenv")
    from jinja2 import Template

    header = directory / "denormal_mode.hpp"
    header.write_text(
        Template(HEADER.read_text()).render(
            C_SYMBOL_PREFIX="probe_", DENORMAL_NAMESPACE="probe_policy"
        )
    )
    source = directory / "probe.cpp"
    source.write_text(
        (Path(__file__).parent / "codegen/denormal_probe.cpp")
        .read_text()
        .replace("DENORMAL_HEADER", header.as_posix())
    )
    build = compile_c(directory, [source], name="fenv", openmp=True)
    lib = ctypes.CDLL(str(build.library))
    lib.read_csr.restype = ctypes.c_uint
    lib.write_csr.argtypes = [ctypes.c_uint]
    lib.guard_contract.restype = ctypes.c_int
    lib.seed_workers.argtypes = [ctypes.POINTER(ctypes.c_uint)]
    lib.read_workers.argtypes = [ctypes.POINTER(ctypes.c_uint)]
    lib.set_worker_modes.argtypes = [ctypes.c_uint, ctypes.POINTER(ctypes.c_uint)]
    lib.restore_worker_modes.argtypes = [ctypes.POINTER(ctypes.c_uint)]
    return lib


@pytest.fixture(autouse=True)
def restore_environment(fenv):
    initial = fenv.read_csr()
    try:
        yield
    finally:
        fenv.write_csr(initial)


def probe_system():
    @fr.block
    def B():
        u = fr.input("u", 3)
        x = fr.state("x", 1, default=[1e-310])
        memory = fr.dstate("memory", 1)
        gain = fr.param("gain", default=1e308)
        half = fr.param("half", default=0.5)
        matrix = fr.math.matrix([[1.0, 2.0, -1.0]])
        fr.dynamics({x: -x})
        fr.next_step({memory: u[0] * gain})
        fr.constrain({x: x * half})
        fr.output(
            "y",
            fr.math.vector(
                [u[0] * gain, u[1] * half, u[2] * half, (x + matrix @ u)[0]]
            ),
        )

    @fr.system
    def S():
        u = fr.input("u", 3)
        b = B("b")
        u >> b.u
        fr.export(y=b.y)

    return S.build("Root")


@pytest.fixture(scope="module")
def compiled(tmp_path_factory):
    directory = tmp_path_factory.mktemp("models")
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.01),
        core.CompileOptions(),
        core.OperationContext(store=directory / "cache", build_verbose=True),
    )
    symbolic = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                probe_system(), settings=compiler_settings, context=compiler_context
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    models = {}
    for resource in ("external_npz", "embedded"):
        for mode in ("inherit", "flush_to_zero"):
            for batch in (False, True):
                options = dict(
                    denormal_mode=mode,
                    resource_mode=resource,
                    build=targets.NativeBuildOptions(),
                )
                target = (
                    targets.NativeBatchTarget(batch_size=8, num_threads=2, **options)
                    if batch
                    else targets.NativeTarget(**options)
                )
                models[resource, mode, batch] = runtime.bind(
                    core.compiler.compile(
                        symbolic.program,
                        target=target,
                        context=compiler_context,
                        options=CompileOptions(
                            prune_unused=symbolic.target_program.description.prune_unused
                        ),
                    )
                )
    return compiler_context, symbolic, models


def evaluate(model):
    u = np.array([1e-310, np.finfo(np.float64).tiny, -0.0])
    x = np.array([1e-310])
    xd = np.zeros(1)
    p = model.to_numpy(model.p.default())
    if isinstance(model, runtime.BatchModel):
        u, x, xd = (np.tile(a, (model.batch_size, 1)) for a in (u, x, xd))
    continuous = model.continuous_fn(0.0, x, xd, u, p)
    discrete = model.discrete_fn(0.0, x, xd, u, p)
    return {
        "continuous": continuous.y,
        "dynamics": continuous.xdot,
        "next_step": continuous.xd_next,
        "discrete": discrete.x_next,
        "discrete_y": discrete.y,
        "observe": model.observe_fn(0.0, x, xd, u, p),
        "constrain": model.constrain_fn(0.0, x, xd, u, p),
        "flow": model.flow_fn(0.0, x, xd, u, p, 0.01),
    }


def test_target_contract():
    for target in (targets.NativeTarget, targets.CppTarget, targets.Px4Target):
        assert target().denormal_mode == "inherit"
        with pytest.raises(ValueError, match="denormal"):
            target(denormal_mode="auto")
    with pytest.raises(ValueError, match="denormal"):
        targets.NativeBatchTarget(2, denormal_mode="preserve")
    with pytest.raises(ValueError, match="PX4"):
        targets.Px4Target(denormal_mode="flush_to_zero")


def test_guard_nested_exception_sticky_and_rounding(fenv):
    assert fenv.guard_contract() == 0


@pytest.mark.parametrize("resource", ["external_npz", "embedded"])
@pytest.mark.parametrize("batch", [False, True])
def test_all_entries_match_hardware_reference(compiled, fenv, resource, batch):
    _, _, models = compiled
    inherit = models[resource, "inherit", batch]
    flush = models[resource, "flush_to_zero", batch]
    original = fenv.read_csr()
    fenv.write_csr(original & ~MASK)
    before = fenv.read_csr()
    actual = evaluate(flush)
    assert fenv.read_csr() & MASK == before & MASK
    # Reference uses the same kernel and inputs with known hardware FTZ+DAZ.
    worker_state = (ctypes.c_uint * 2)()
    if batch:
        fenv.set_worker_modes(MASK, worker_state)
    else:
        fenv.write_csr(before | MASK)
    try:
        expected = evaluate(inherit)
        assert fenv.read_csr() & MASK == MASK  # inherit does not reset caller settings
    finally:
        if batch:
            fenv.restore_worker_modes(worker_state)
        fenv.write_csr(before)
    preserved = evaluate(inherit)
    assert fenv.read_csr() & MASK == before & MASK
    for name in actual:
        np.testing.assert_array_equal(
            actual[name].view(np.uint64), expected[name].view(np.uint64)
        )
    assert np.asarray(preserved["observe"]).reshape(-1, 4)[0, 0] > 0.009
    assert np.asarray(actual["observe"]).reshape(-1, 4)[0, 0] == 0
    assert np.asarray(preserved["observe"]).reshape(-1, 4)[0, 1] > 0
    assert np.asarray(actual["observe"]).reshape(-1, 4)[0, 1] == 0
    assert np.signbit(np.asarray(actual["observe"]).reshape(-1, 4)[0, 2])
    assert inherit.artifact.key != flush.artifact.key
    assert (
        flush.target_program.description.native_options.denormal_mode == "flush_to_zero"
    )
    if batch:
        assert (
            "ENABLE_OPENMP"
            in flush.artifact.file(artifacts.ArtifactFile.BUILD_LOG).read_text()
        )


def test_existing_openmp_worker_state_is_restored(compiled, fenv):
    model = compiled[2]["external_npz", "flush_to_zero", True]
    before = (ctypes.c_uint * 2)()
    after = (ctypes.c_uint * 2)()
    fenv.seed_workers(before)
    try:
        for _ in range(3):
            assert not np.asarray(evaluate(model)["observe"])[:, 0].any()
        fenv.read_workers(after)
        for start, end in zip(before, after, strict=True):
            assert start & ~0x3F == end & ~0x3F
    finally:
        fenv.restore_workers()


def test_thread_pool_alternation_and_error_exit(compiled, fenv):
    model = compiled[2]["external_npz", "flush_to_zero", False]
    barrier = Barrier(2)

    def worker(bits):
        original = fenv.read_csr()
        seeded = (original & ~0xE07F) | bits
        fenv.write_csr(seeded)
        barrier.wait(timeout=10)
        try:
            for _ in range(5):
                evaluate(model)
                with pytest.raises(ValueError):
                    model.observe_fn(
                        0, np.zeros(2), np.zeros(1), np.zeros(3), model.p.default()
                    )
                assert fenv.read_csr() & ~0x3F == seeded & ~0x3F
        finally:
            fenv.write_csr(original)
        return seeded

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker, bits) for bits in (0, 0x2040)]
        assert [f.result(timeout=30) & MASK for f in futures] == [0, 0x40]


@pytest.mark.parametrize("batch", [False, True])
def test_archive_new_process_and_mode_mismatch(compiled, tmp_path, batch):
    context, _, models = compiled
    model = models["external_npz", "flush_to_zero", batch]
    bundle = core.artifacts.save(model.target_program, output_dir=tmp_path / "bundle")
    assert (
        core.artifacts.open(bundle).describe().target.denormal_mode == "flush_to_zero"
    )
    (
        targets.NativeBatchTarget(8, denormal_mode="flush_to_zero")
        if batch
        else targets.NativeTarget(denormal_mode="flush_to_zero")
    )
    restored = runtime.bind(bundle)
    np.testing.assert_array_equal(
        evaluate(restored)["observe"], evaluate(model)["observe"]
    )
    wrong = targets.NativeBatchTarget(8) if batch else targets.NativeTarget()
    with pytest.raises(TypeError):
        runtime.bind(bundle, target=wrong)
    script = tmp_path / "restore.py"
    script.write_text(f"""from fly_ruler_core import runtime, targets
import numpy as np
target=targets.{"NativeBatchTarget(8," if batch else "NativeTarget("}
    denormal_mode='flush_to_zero')
m=runtime.bind({str(bundle)!r})
u=np.array([1e-310,np.finfo(float).tiny,-0.0]); x=np.array([1e-310]); xd=np.zeros(1)
{"u,x,xd=(np.tile(a,(8,1)) for a in (u,x,xd))" if batch else ""}
y=m.observe_fn(0,x,xd,u,m.p.default())
assert np.asarray(y).reshape(-1,4)[0,0] == 0
""")
    subprocess.run(
        [sys.executable, str(script)], check=True, capture_output=True, text=True
    )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_other_backends_same_synthetic_probe(backend, tmp_path):
    output = tmp_path / backend
    subprocess.run(
        [sys.executable, str(EXAMPLE), "--backend", backend, "--output", str(output)],
        check=True,
        capture_output=True,
        text=True,
        env=os.environ | {"JAX_PLATFORMS": "cpu", "JAX_ENABLE_X64": "true"},
    )
    report = json.loads((output / "report.json").read_text())
    probe = np.array(report["probe"]).reshape(-1)
    assert probe[4] == 4.0
    assert probe[0] == 0.0 or abs(probe[0] - 0.01) < 1e-15
    destination = os.environ.get("FLYRULER_SUBNORMAL_REPORT")
    if destination:
        directory = Path(destination)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{backend}.json").write_text(json.dumps(report, indent=2))


@pytest.mark.parametrize("mode", ["inherit", "flush_to_zero"])
@pytest.mark.parametrize("resource", ["external_npz", "embedded"])
def test_cpp_deployment_all_public_entries(compiled, tmp_path, mode, resource):
    context, symbolic, _ = compiled
    directory = tmp_path / "cpp"
    project = core.projects.export(
        symbolic.target_program,
        target=targets.CppTarget(denormal_mode=mode, resource_mode=resource),
        output_dir=directory,
        context=context,
    )
    assert project.description.denormal_mode == mode
    constructor = "Model model;"
    if project.description.cpp.constructor == "resource_path":
        resource_path = json.dumps(
            str(project.artifact.file(core.artifacts.ArtifactFile.NATIVE_RESOURCES))
        )
        constructor = f"Model model({resource_path});"
    p = symbolic.to_numpy(symbolic.p.default()).ravel()
    params = ",".join(float(v).hex() for v in p)
    consumer = directory / "examples/smoke.cpp"
    consumer.write_text(
        f"""#include "MODEL_HEADER"
using Model = MODEL_TYPE;
#include <immintrin.h>
#include <cmath>
#include <thread>
#include <atomic>
int main() {{
  std::atomic<int> failure{{0}};
  auto evaluate = [&]() {{
    {constructor}
    const auto original = _mm_getcsr();
    _mm_setcsr((original & ~0xe07fu) | 0x2000u);
    const auto before = _mm_getcsr();
    double x[]={{1e-310}}, xd[]={{0}}, u[]={{1e-310,2.2250738585072014e-308,-0.0}};
    double p[]={{{params}}};
    double dx[Model::N_XDOT]={{}}, xn[Model::N_X]={{}},
      mn[Model::N_XD]={{}}, y[Model::N_Y]={{}}, e[1]={{}};
    model.continuous(0,{{x,Model::N_X}},{{xd,Model::N_XD}},{{u,Model::N_U}},{{p,Model::N_P}},{{dx,Model::N_XDOT}},{{mn,Model::N_XD}},{{y,Model::N_Y}},{{e,Model::N_E}});
    if ({"mn[0]!=0" if mode == "flush_to_zero" else "mn[0]<.009"}) failure=1;
    model.observe(0,{{x,Model::N_X}},{{xd,Model::N_XD}},{{u,Model::N_U}},{{p,Model::N_P}},{{y,Model::N_Y}});
    if ({"y[0]!=0" if mode == "flush_to_zero" else "y[0]<.009"}) failure=2;
    model.constrain(0,{{x,Model::N_X}},{{xd,Model::N_XD}},{{u,Model::N_U}},{{p,Model::N_P}},{{xn,Model::N_X}});
    if ({"xn[0]!=0" if mode == "flush_to_zero" else "xn[0]<=0"}) failure=3;
    model.discrete(0,{{x,Model::N_X}},{{xd,Model::N_XD}},{{u,Model::N_U}},{{p,Model::N_P}},{{xn,Model::N_X}},{{mn,Model::N_XD}},{{y,Model::N_Y}},{{e,Model::N_E}});
    if ({"mn[0]!=0" if mode == "flush_to_zero" else "mn[0]<.009"}) failure=4;
    if ((_mm_getcsr() & ~0x3fu)!=(before & ~0x3fu)) failure=5;
    _mm_setcsr(original);
  }};
  std::thread first(evaluate), second(evaluate);
  first.join(); second.join();
  return failure;
}}
""".replace("MODEL_HEADER", project.description.cpp.header).replace(
            "MODEL_TYPE", project.description.cpp.model_type
        )
    )
    build = directory / "build"
    subprocess.run(
        ["cmake", "-S", str(directory), "-B", str(build)],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["cmake", "--build", str(build), "--parallel", "2"],
        check=True,
        capture_output=True,
        text=True,
    )
    executable = next(
        build.rglob(
            project.description.smoke_target + (".exe" if os.name == "nt" else "")
        )
    )
    subprocess.run([str(executable)], check=True, capture_output=True, text=True)


def test_off_cache_save_and_missing_policy_rejection(compiled, tmp_path):
    symbolic = compiled[1]
    compiler_context = core.OperationContext()
    target = targets.NativeTarget(denormal_mode="flush_to_zero")
    native = runtime.bind(
        core.compiler.compile(
            symbolic.program,
            target=target,
            context=compiler_context,
            options=CompileOptions(
                prune_unused=symbolic.target_program.description.prune_unused
            ),
        )
    )
    bundle = core.artifacts.save(
        native.target_program, output_dir=tmp_path / "off-bundle"
    )
    assert (
        core.artifacts.open(bundle).describe().target.denormal_mode == "flush_to_zero"
    )
    runtime.bind(bundle)
    default = compiled[2]["external_npz", "inherit", False]
    old = core.artifacts.save(
        default.target_program, output_dir=tmp_path / "old-bundle"
    )
    manifest = json.loads((old / "manifest.json").read_text())
    del manifest["metadata"]["target_config"]["denormal_mode"]
    (old / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="denormal_mode"):
        runtime.bind(old)


def test_ordinary_values_and_source_derivatives_are_unchanged(compiled):
    import casadi as ca

    context, symbolic, models = compiled
    u = ca.MX.sym("u", 3)
    parameters = symbolic.p.build({"Root.b::gain": 2.0})
    y = symbolic.observe_fn(0, [0.25], [0], u, parameters)
    # Nonlinear consumer makes the HVP nonzero; AD remains on the source graph.
    loss = ca.dot(y, y) / 2
    direction = ca.DM([0, 0.3, -0.2])
    derivatives = ca.Function(
        "derivatives",
        [u],
        [
            ca.jacobian(y, u),
            ca.jtimes(y, u, direction),
            ca.jtimes(ca.gradient(loss, u), u, direction),
        ],
    )
    point = np.array([0.0, 0.5, -0.25])
    before = [np.asarray(a) for a in derivatives(point)]
    jacobian = np.array([[2, 0, 0], [0, 0.5, 0], [0, 0, 0.5], [1, 2, -1]])
    tangent = np.array([0, 0.3, -0.2])
    expected_ad = (
        jacobian,
        (jacobian @ tangent)[:, None],
        (jacobian.T @ jacobian @ tangent)[:, None],
    )
    for actual, expected in zip(before, expected_ad, strict=True):
        np.testing.assert_allclose(actual, expected, atol=1e-15)
    for mode in ("inherit", "flush_to_zero"):
        model = models["external_npz", mode, False]
        args = (
            0.0,
            np.array([0.25]),
            np.zeros(1),
            point,
            symbolic.to_numpy(parameters).ravel(),
        )
        np.testing.assert_array_equal(
            model.observe_fn(*args), np.asarray(symbolic.observe_fn(*args)).ravel()
        )
        np.testing.assert_array_equal(
            model.discrete_fn(*args).x_next,
            np.asarray(symbolic.discrete_fn(*args).x_next).ravel(),
        )
        # Conversion reuses the mathematical program rather than modifying AD.
        core.compiler.compile(
            symbolic.program,
            target=targets.NativeTarget(denormal_mode=mode),
            context=context,
            options=CompileOptions(
                prune_unused=symbolic.target_program.description.prune_unused
            ),
        )
        for actual, expected in zip(derivatives(point), before, strict=True):
            np.testing.assert_array_equal(np.asarray(actual), expected)


def test_batch_without_openmp(compiled, tmp_path, fenv):
    compiler_context = core.OperationContext(store=tmp_path / "serial")
    model = runtime.bind(
        core.compiler.compile(
            compiled[1].program,
            target=targets.NativeBatchTarget(
                8,
                denormal_mode="flush_to_zero",
                build=targets.NativeBuildOptions(
                    cmake_args=("-DCMAKE_DISABLE_FIND_PACKAGE_OpenMP=TRUE",)
                ),
            ),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=compiled[1].target_program.description.prune_unused
            ),
        )
    )
    before = fenv.read_csr()
    actual = evaluate(model)
    assert not np.asarray(actual["observe"])[:, 0].any()
    assert fenv.read_csr() & MASK == before & MASK
