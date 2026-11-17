"""用同步探针验证真正的 C++ 重叠，而不是以线程池启动次数代替并发。"""

import importlib.util
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pybind11
import pytest
from fly_ruler_core import runtime, targets
from jinja2 import Environment, FileSystemLoader, StrictUndefined

TEMPLATES = Path(__file__).parents[2] / "python/fly_ruler_core/codegen/casadi/templates"


@pytest.fixture(scope="module", params=[(1, False), (2, False), (1, True), (2, True)])
def probe(tmp_path_factory, request):
    batch, resources = request.param
    module_name = f"_native_concurrency_probe_{batch}_{int(resources)}"
    directory = tmp_path_factory.mktemp("native-concurrency")
    # The probe replaces only the generated C math kernel. The production
    # wrapper, workspace ownership, locking and GIL boundaries are unchanged.
    header = r"""
#pragma once
#include <atomic>
#include <chrono>
#include <thread>
using casadi_int = long long;
using casadi_real = double;
inline std::atomic<int> active{0}, peak{0};
inline std::atomic<bool> rendezvous{false};
inline int overlap_target = 2;
inline int evaluate(const double** arg, double** res, casadi_int*, double* w, int) {
    int count = ++active;
    int prior = peak.load();
    while (prior < count && !peak.compare_exchange_weak(prior, count)) {}
    w[0] = arg[1][0];
    auto until = std::chrono::steady_clock::now() + std::chrono::milliseconds(500);
    if (rendezvous) {
        while (peak.load() < overlap_target && std::chrono::steady_clock::now() < until)
            std::this_thread::yield();
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(10));
    res[0][0] = w[0] * 2;
    --active;
    return 0;
}
"""
    for name in [
        "continuous_fn",
        "discrete_fn",
        "constrain_fn",
        "observe_fn",
        "flow_fn",
    ]:
        header += f"""
inline void probe_{name}_incref() {{}}
inline void probe_{name}_decref() {{}}
inline int probe_{name}_checkout() {{ return 0; }}
inline void probe_{name}_release(int) {{}}
inline int probe_{name}_work(
    casadi_int* a, casadi_int* r, casadi_int* i, casadi_int* w) {{
    *a=7; *r=4; *i=0; *w=1; return 0;
}}
inline int probe_{name}(
    const double** a, double** r, casadi_int* i, double* w, int m) {{
    return evaluate(a,r,i,w,m);
}}
"""
    (directory / "combined.h").write_text(header)
    (directory / "resources").mkdir()
    (directory / "resources/native_resources.hpp").write_text(r"""
#pragma once
#include <string>
inline int resource_allocations = 0;
namespace probe_resources {
class NativeResources {
    double value = 1;
public:
    explicit NativeResources(const std::string&) { ++resource_allocations; }
    const double* data() const { return &value; }
};
}
""")
    environment = Environment(
        loader=FileSystemLoader(TEMPLATES), undefined=StrictUndefined
    )
    source = environment.get_template("native_python/wrapper.cpp.jinja2").render(
        MODULE_NAME=module_name,
        C_SYMBOL_PREFIX="probe_",
        C_SYMBOLS={
            name + suffix: "probe_" + name + suffix
            for name in (
                "continuous_fn",
                "constrain_fn",
                "discrete_fn",
                "observe_fn",
                "flow_fn",
            )
            for suffix in ("", "_incref", "_decref", "_work", "_checkout", "_release")
        },
        DENORMAL_NAMESPACE="probe_policy",
        RESOURCE_NAMESPACE="probe_resources",
        RESOURCE_HEADER="resources/native_resources.hpp",
        DENORMAL_MODE="inherit",
        HAS_RESOURCES=resources,
        HAS_OBSERVE=True,
        FLOW_NAME="flow_fn",
        N_X=1,
        N_XDOT=1,
        N_XD=1,
        N_U=1,
        N_P=1,
        N_Y=1,
        N_E=1,
        BATCH_SIZE=batch,
        IS_BATCH="true" if batch > 1 else "false",
        NUM_THREADS=batch,
        DT="0.01",
    )
    end = source.rfind("}")
    source = (
        source[:end]
        + """
    m.def("reset_probe", [](bool wait) {
        peak=0; rendezvous=wait; overlap_target=BATCH_SIZE*2;
    });
    m.def("peak_calls", []() { return peak.load(); });
"""
        + source[end:]
    )
    end = source.rfind("}")
    address = (
        "reinterpret_cast<std::uintptr_t>(r.resources_owner.get())"
        if resources
        else "0"
    )
    allocations = "resource_allocations" if resources else "0"
    source = (
        source[:end]
        + f"""
    m.def("resource_address", [](const NativeRuntime& r) {{ return {address}; }});
    m.def("resource_allocations", []() {{ return {allocations}; }});
"""
        + source[end:]
    )
    (directory / "wrapper.cpp").write_text(source)
    (directory / "CMakeLists.txt").write_text(f"""
cmake_minimum_required(VERSION 3.20)
project(probe LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 17)
find_package(Python COMPONENTS Interpreter Development.Module REQUIRED)
find_package(pybind11 CONFIG REQUIRED)
pybind11_add_module({module_name} wrapper.cpp)
find_package(OpenMP REQUIRED)
target_link_libraries({module_name} PRIVATE OpenMP::OpenMP_CXX)
target_compile_definitions({module_name} PRIVATE ENABLE_OPENMP)
""")
    subprocess.run(
        [
            "cmake",
            "-S",
            str(directory),
            "-B",
            str(directory / "build"),
            f"-Dpybind11_DIR={pybind11.get_cmake_dir()}",
            f"-DPython_EXECUTABLE={sys.executable}",
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["cmake", "--build", str(directory / "build"), "--config", "Release"],
        check=True,
        capture_output=True,
    )
    extension = next(
        p
        for p in (directory / "build").rglob(module_name + ".*")
        if p.suffix in (".so", ".pyd")
    )
    spec = importlib.util.spec_from_file_location(module_name, extension)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    if resources:
        module._initialize_resources("")
    return module, batch


@pytest.mark.parametrize(
    "entry", ["continuous_fn", "discrete_fn", "constrain_fn", "observe_fn", "flow_fn"]
)
def test_independent_runtimes_really_overlap(probe, entry):
    probe, batch = probe
    a, b = probe._create_runtime(), probe._create_runtime()
    probe.reset_probe(True)

    def run(runtime, value):
        args = [
            np.array([0.0]),
            np.full((batch, 1), value),
            *[np.zeros((batch, 1)) for _ in range(3)],
        ]
        if entry == "flow_fn":
            args.append(np.full((batch, 1), 0.01))
        result = {
            "continuous_fn": runtime.continuous_fn,
            "discrete_fn": runtime.discrete_fn,
            "constrain_fn": runtime.constrain_fn,
            "observe_fn": runtime.observe_fn,
            "flow_fn": runtime.flow_fn,
        }[entry](*args)
        output = result[0] if isinstance(result, tuple) else result
        np.testing.assert_array_equal(output.reshape(-1), np.full(batch, 2 * value))

    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(run, a, 3), pool.submit(run, b, 7)]
        for future in futures:
            future.result(timeout=10)
    assert probe.peak_calls() == batch * 2


def test_one_runtime_serializes_all_entry_points(probe):
    probe, batch = probe
    runtime = probe._create_runtime()
    probe.reset_probe(False)
    args = [np.zeros((batch, 1)) for _ in range(5)]
    with ThreadPoolExecutor(4) as pool:
        futures = [
            pool.submit(fn, *args)
            for fn in [
                runtime.continuous_fn,
                runtime.discrete_fn,
                runtime.constrain_fn,
                runtime.observe_fn,
            ]
            * 4
        ]
        for future in futures:
            future.result(timeout=10)
    assert probe.peak_calls() == batch


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
@pytest.mark.parametrize("batch", [False, True])
def test_same_artifact_loads_have_independent_contexts(mode, batch, tmp_path):
    import gc
    from inspect import getclosurevars

    import fly_ruler_core as core

    from .test_matrix_resources import matrix_system, point

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    target = (
        targets.NativeBatchTarget(2, num_threads=2, resource_mode=mode)
        if batch
        else targets.NativeTarget(resource_mode=mode)
    )
    original = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                matrix_system(), settings=compiler_settings, context=compiler_context
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    saved = core.artifacts.save(original.target_program, output_dir=tmp_path / "saved")
    a = runtime.bind(saved)
    b = runtime.bind(saved)
    context_a = getclosurevars(a.functions.continuous_fn).nonlocals["native"]
    context_b = getclosurevars(b.functions.continuous_fn).nonlocals["native"]
    assert context_a is not context_b
    queries = np.stack([point(0.25), point(0.75)]) if batch else point(0.25)

    def run(model):
        return model.to_numpy(
            model.continuous_fn(
                0.0, model.x.build(), model.xd.build(), queries, model.p.build()
            ).y
        ).copy()

    expected = run(original)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(run, [a, b] * 8))
    for result in results:
        np.testing.assert_allclose(result, expected)
    retained = run(b)
    del a, context_a, original
    gc.collect()
    np.testing.assert_allclose(run(b), retained)


def test_runtime_resources_are_shared_and_outputs_are_owned(probe):
    module, batch = probe
    a, b = module._create_runtime(), module._create_runtime()
    assert module.resource_address(a) == module.resource_address(b)
    assert module.resource_allocations() == (1 if module.resource_address(a) else 0)
    module.reset_probe(False)
    args = [np.zeros((batch, 1)) for _ in range(5)]
    args[1][:] = 3
    first = a.continuous_fn(*args)[0]
    args[1][:] = 7
    a.continuous_fn(*args)
    del a
    np.testing.assert_array_equal(
        b.continuous_fn(*args)[0].reshape(-1), np.full(batch, 14)
    )
    np.testing.assert_array_equal(first.reshape(-1), np.full(batch, 6))
