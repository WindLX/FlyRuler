from __future__ import annotations

import argparse
import importlib.metadata
import importlib.resources
import io
import json
import os
import shutil
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path
from urllib.error import HTTPError

import fly_ruler_core as core
import numpy as np
from fly_ruler_core import runtime, targets
from fly_ruler_core.model import VariableInfo
from fly_ruler_core.runtime import jax_config as jax_runtime


def _system():
    import fly_ruler_core as fr

    @fr.block
    def Plant():
        command = fr.input("command", 1)
        position = fr.state("position", 1, default=[1.0])
        memory = fr.dstate("memory", 1, default=[-0.25])
        table = fr.resource.interpolator(
            name="release_asset",
            grid_points=[np.array([0.0, 1.0])],
            values=np.array([2.0, 3.0]),
        )
        fr.dynamics({position: command - 0.2 * position})
        fr.next_step({memory: position})
        fr.output("position_out", position)
        fr.output("memory_out", memory)
        fr.output("asset_value", table(command))

    @fr.system
    def Aircraft():
        command = fr.input("command", 1)
        plant = Plant("plant")
        command >> plant.command
        fr.export(position=plant.position_out, memory=plant.memory_out)

    return Aircraft.build("Root")


def _rollout(backend, system, work: Path, persist: bool):
    from fly_ruler_std.runtime.record import Loader, Recorder

    cache = work / "artifacts"
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                system,
                settings=core.ModelSettings(dt=0.01, integrator="rk4"),
                context=core.OperationContext(store=cache if persist else None),
            ),
            target=backend,
            context=core.OperationContext(store=cache if persist else None),
        )
    )
    if persist and model.artifact is None:
        raise AssertionError("Compiler did not publish an artifact")

    if backend.name in ("numpy", "jax"):
        from fly_ruler_std.runtime.env import JaxEnv, NumpyEnv

        environment = NumpyEnv(model) if backend.name == "numpy" else JaxEnv(model)
        initial = environment.reset()
        np.testing.assert_allclose(model.to_numpy(initial.x).reshape(-1), [1.0])
        np.testing.assert_allclose(model.to_numpy(initial.xd).reshape(-1), [-0.25])
        action = model.u.build({"Root::command": [0.25]})
        next_state, info = environment.step(initial, action)
        expected = model.discrete_fn(
            initial.t, initial.x, initial.xd, action, initial.p
        )
        for actual, value in zip(
            (next_state.x, next_state.xd, next_state.y, next_state.effects),
            expected,
            strict=True,
        ):
            np.testing.assert_allclose(model.to_numpy(actual), model.to_numpy(value))
        np.testing.assert_allclose(model.to_numpy(next_state.t), model.dt)
        np.testing.assert_allclose(model.to_numpy(next_state.step_count), 1)
        assert info["effects"] is next_state.effects
        if backend.name == "jax":
            from fly_ruler_std.runtime.env import JaxVectorizedEnv

            vector_env = JaxVectorizedEnv(model, num_envs=4)
            vector_state = vector_env.reset()
            vector_action = model.backend.array(
                np.repeat(model.to_numpy(action).reshape(1, -1), 4, axis=0),
                (4, model.n_u),
            )
            vector_next, _ = vector_env.step(vector_state, vector_action)
            np.testing.assert_allclose(
                model.to_numpy(vector_next.x),
                np.repeat(model.to_numpy(next_state.x).reshape(1, -1), 4, axis=0),
            )

    x = model.x.build()
    np.testing.assert_allclose(model.to_numpy(x).reshape(-1), [1.0])
    np.testing.assert_allclose(
        model.to_numpy(model.x.build({"Root.plant::position": [0.5]})).reshape(-1),
        [0.5],
    )
    xd = model.xd.build()
    np.testing.assert_allclose(model.to_numpy(xd).reshape(-1), [-0.25])
    np.testing.assert_allclose(
        model.to_numpy(model.xd.build({"Root.plant::memory": [0.75]})).reshape(-1),
        [0.75],
    )
    u = model.u.build({"Root::command": [0.25]})
    p = model.p.build()
    rows = []
    for step in range(10):
        x, xd, y, _effects = model.discrete_fn(step * model.dt, x, xd, u, p)
        x_np = model.to_numpy(x).reshape(-1)
        xd_np = model.to_numpy(xd).reshape(-1)
        y_np = model.to_numpy(y).reshape(-1)
        rows.append((x_np.tolist(), xd_np.tolist(), y_np.tolist()))
    if any(
        not np.isfinite(np.asarray(value, dtype=float)).all()
        for row in rows
        for value in row
    ):
        raise AssertionError(f"Non-finite trajectory for {backend.name}")

    record_rows = []
    if persist:
        recorder = Recorder(model, work / "results")
        x_current = model.x.build({"Root.plant::position": [1.0]})
        xd_current = model.xd.build()
        for step in range(10):
            x_next, xd_next, y_next, _effects = model.discrete_fn(
                step * model.dt, x_current, xd_current, u, p
            )
            record_row = (
                model.to_numpy(x_current).reshape(-1).tolist(),
                model.to_numpy(xd_current).reshape(-1).tolist(),
                model.to_numpy(model.y.read(y_next, by="path")["Root::position"])
                .reshape(-1)
                .tolist(),
            )
            record_rows.append(record_row)
            recorder.record(
                step=step,
                time=step * model.dt,
                x=x_current,
                xd=xd_current,
                y=y_next,
                u=u,
            )
            x_current, xd_current = x_next, xd_next
        with redirect_stdout(io.StringIO()):
            recorder.save("release_acceptance")
        loader = Loader(work / "results", "release_acceptance", model=model)
        loaded_x = loader.get_x("Root.plant::position")
        loaded_xd = loader.get_xd("Root.plant::memory")
        loaded_y = loader.get_y("Root::position")
        expected_x = np.asarray([row[0] for row in record_rows])
        expected_xd = np.asarray([row[1] for row in record_rows])
        expected_y = np.asarray([row[2] for row in record_rows])
        np.testing.assert_allclose(loaded_x, expected_x, rtol=0.0, atol=0.0)
        np.testing.assert_allclose(loaded_xd, expected_xd, rtol=0.0, atol=0.0)
        np.testing.assert_allclose(loaded_y, expected_y, rtol=0.0, atol=0.0)
    return model, rows, record_rows


def _templates(directory):
    return [
        item
        for child in directory.iterdir()
        for item in ([child] if child.is_file() else _templates(child))
        if item.name.endswith(".jinja2")
    ]


def _cpp_project_check(model, work: Path) -> dict[str, object]:
    import fly_ruler_core as core

    project_name = "flyruler_release_acceptance"
    output_dir = work / "cpp-project"
    project = core.projects.export(
        model.target_program,
        target=targets.CppTarget(project_name=project_name),
        output_dir=output_dir,
    )
    build_dir = output_dir / "build"
    subprocess.run(["cmake", "-S", str(output_dir), "-B", str(build_dir)], check=True)
    subprocess.run(
        ["cmake", "--build", str(build_dir), "--config", "Release"], check=True
    )
    smoke_name = project.description.smoke_target + (".exe" if os.name == "nt" else "")
    smoke_path = next(
        path
        for path in (
            build_dir / smoke_name,
            build_dir / "Release" / smoke_name,
            output_dir / smoke_name,
        )
        if path.is_file()
    )
    arguments = [str(smoke_path)]
    if project.description.cpp.constructor == "resource_path":
        arguments.append(
            str(project.artifact.file(core.artifacts.ArtifactFile.NATIVE_RESOURCES))
        )
    result = subprocess.run(arguments, check=True, capture_output=True, text=True)
    parsed = {}
    for line in result.stdout.splitlines():
        label, *values = line.split()
        parsed[label] = np.asarray([float(value) for value in values], dtype=float)
    x_next = parsed.get("x_next")
    y = parsed.get("y")
    if x_next is None or y is None or x_next.size == 0 or y.size == 0:
        raise AssertionError(f"C++ smoke output is incomplete: {result.stdout!r}")
    if x_next.size != model.n_x or y.size != model.n_y:
        raise AssertionError(
            f"C++ smoke output dimensions are invalid: {result.stdout!r}"
        )
    if not np.isfinite(x_next).all() or not np.isfinite(y).all():
        raise AssertionError(f"C++ smoke output is non-finite: {result.stdout!r}")
    # C++ smoke 显式调用 initialize；Python 对照使用同一份模型初值。
    runtime = model.backend.runtime_factory()
    expected_x, _expected_xd, expected_y, _expected_effects = model.discrete_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        runtime.zeros((model.n_u,)),
        model.p.default(),
    )
    np.testing.assert_allclose(
        x_next,
        model.to_numpy(expected_x).reshape(-1),
        rtol=1e-6,
        atol=1e-7,
    )
    np.testing.assert_allclose(
        y,
        model.to_numpy(expected_y).reshape(-1),
        rtol=1e-6,
        atol=1e-7,
    )
    return {
        "target": project.target,
        "smoke": smoke_path.name,
        "x_next": x_next.tolist(),
        "y": y.tolist(),
    }


def _matrix_order_values[ArrayT](
    model: runtime.RuntimeInstance[ArrayT], inputs: dict[str, np.ndarray]
) -> dict[str, np.ndarray]:
    build_values: dict[str | VariableInfo, runtime.BuildValue[ArrayT]] = {}
    for path, value in inputs.items():
        build_values[path] = value
    u = model.u.build(build_values)
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.build()
    )
    values = model.y.read(result.y, by="path")
    return {
        name: model.to_numpy(values[f"Root::{name}"]).reshape(-1)
        for name in ("flat", "restored", "rotated", "quaternion")
    }


def _matrix_order_acceptance(backends: tuple[str, ...]) -> dict[str, object]:
    import fly_ruler_core as core
    import fly_ruler_core as fr
    from fly_ruler_std.libs.rotation import RotationMatrix

    @fr.system
    def MatrixOrder() -> None:
        matrix = fr.input("matrix", (3, 3), description="行主序 SO(3) 矩阵")
        vector = fr.input("vector", (3,))
        flat = fr.math.reshape(matrix, (9,))
        restored = fr.math.reshape(flat, (3, 3))
        quaternion = RotationMatrix.to_quaternion(restored)
        fr.export(
            flat=flat,
            restored=restored,
            rotated=RotationMatrix.rotate_vector(restored, vector),
            quaternion=quaternion,
        )

    matrix = np.array(
        [[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64
    )
    vector = np.array([1.0, 2.0, 3.0], dtype=np.float64)
    inputs = {"Root::matrix": matrix, "Root::vector": vector}
    expected_quaternion = np.array(
        [np.sqrt(0.5), 0.0, 0.0, np.sqrt(0.5)], dtype=np.float64
    )
    results: dict[str, dict[str, np.ndarray]] = {}
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    builder = MatrixOrder.build("Root")
    if "numpy" in backends:
        results["numpy"] = _matrix_order_values(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.numpy,
                    options=compiler_options,
                    context=compiler_context,
                )
            ),
            inputs,
        )
    if "casadi" in backends:
        results["casadi"] = _matrix_order_values(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.casadi,
                    options=compiler_options,
                    context=compiler_context,
                )
            ),
            inputs,
        )
    if "jax" in backends:
        results["jax"] = _matrix_order_values(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.jax,
                    options=compiler_options,
                    context=compiler_context,
                )
            ),
            inputs,
        )

    expected_flat = matrix.reshape(-1, order="C")
    expected_rotated = matrix @ vector
    for name, values in results.items():
        np.testing.assert_array_equal(values["flat"], expected_flat)
        np.testing.assert_array_equal(values["restored"], expected_flat)
        np.testing.assert_allclose(values["rotated"], expected_rotated, atol=1e-12)
        np.testing.assert_allclose(
            values["quaternion"], expected_quaternion, atol=1e-12
        )
        if not np.isfinite(np.concatenate(tuple(values.values()))).all():
            raise AssertionError(
                f"Matrix-order case returned non-finite values on {name}"
            )
    return {
        "backends": sorted(results),
        "row_major_flatten_and_reshape": expected_flat.tolist(),
        "rotated_vector": expected_rotated.tolist(),
        "rotation_quaternion": expected_quaternion.tolist(),
        "rotation_matrix_to_quaternion": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--mode", choices=("basic", "backend", "all"), default="all")
    parser.add_argument(
        "--backend", choices=("numpy", "casadi", "jax", "all"), default="all"
    )
    parser.add_argument("--skip-native", action="store_true")
    parser.add_argument("--prepare-native-bundle", action="store_true")
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    selected = ("numpy", "casadi", "jax") if args.backend == "all" else (args.backend,)
    if "jax" in selected and args.mode in ("backend", "all"):
        os.environ.setdefault("JAX_PLATFORMS", "cpu")
        os.environ.setdefault("JAX_ENABLE_X64", "true")
        os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
    import fly_ruler_core as core

    if args.prepare_native_bundle:
        compiler_settings, compiler_options, compiler_context = (
            core.ModelSettings(dt=0.01, integrator="rk4"),
            core.CompileOptions(),
            core.OperationContext(store=work / "bundle-cache"),
        )
        reference = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    _system(), settings=compiler_settings, context=compiler_context
                ),
                target=targets.casadi,
                options=compiler_options,
                context=compiler_context,
            )
        )
        native = runtime.bind(
            core.compiler.compile(
                reference.program,
                target=targets.NativeTarget(),
                context=compiler_context,
            )
        )
        core.artifacts.save(native.target_program, output_dir=work / "native-bundle")
        return

    if "jax" in selected and args.mode in ("backend", "all"):
        jax_runtime.configure_jax_runtime(
            jax_runtime.JaxRuntimePolicy(
                platforms=("cpu",), enable_x64=True, preallocate=False
            )
        )
    if args.mode in ("backend", "all"):
        results = {}
        for name in selected:
            if name == "numpy":
                backend = targets.numpy
            elif name == "casadi":
                backend = targets.casadi
            else:
                backend = targets.jax
            model, trajectory, _record_rows = _rollout(
                backend, _system(), work / name, False
            )
            results[name] = {
                "steps": len(trajectory),
                "trajectory": trajectory,
            }
        if "numpy" in results:
            reference_trajectory = results["numpy"]["trajectory"]
        else:
            _numpy_model, numpy_trajectory, _numpy_record_rows = _rollout(
                targets.numpy, _system(), work / "reference", False
            )
            reference_trajectory = numpy_trajectory
        for name in results:
            candidate = results[name]["trajectory"]
            for component in range(3):
                np.testing.assert_allclose(
                    [row[component] for row in candidate],
                    [row[component] for row in reference_trajectory],
                    rtol=1e-7,
                    atol=1e-9,
                )
        evidence = {
            "backends": {
                name: {"steps": result["steps"], "trajectory_components": 3}
                for name, result in results.items()
            },
            "backend_trajectory_steps_verified": 10,
        }
        if args.mode == "all":
            model, trajectory, record_rows = _rollout(
                targets.numpy, _system(), work, True
            )
            evidence["steps"] = len(trajectory)
            evidence["artifact"] = str(model.artifact.path) if model.artifact else None
            templates = _templates(importlib.resources.files("fly_ruler_core"))
            if not templates or any(
                not item.is_file() or not item.read_text(encoding="utf-8")
                for item in templates
            ):
                raise AssertionError(
                    "One or more packaged codegen templates are missing or empty"
                )
            evidence["templates"] = len(templates)
    else:
        model, trajectory, record_rows = _rollout(targets.numpy, _system(), work, True)
        evidence = {
            "steps": len(trajectory),
            "artifact": str(model.artifact.path) if model.artifact else None,
        }
        templates = _templates(importlib.resources.files("fly_ruler_core"))
        if not templates or any(
            not item.is_file() or not item.read_text(encoding="utf-8")
            for item in templates
        ):
            raise AssertionError(
                "One or more packaged Python codegen templates are missing or empty"
            )
        evidence["templates"] = len(templates)
    if args.mode == "basic":
        import re
        from urllib.request import urlopen

        from fly_ruler_std.runtime import graph

        # 在全新安装环境中读取包内网页，不能依赖源码工作目录或Node/Deno。
        with graph.start(model, open_browser=False) as server:
            with urlopen(server.url + "/api/system", timeout=5) as result:
                topology = json.load(result)
            with urlopen(server.url, timeout=5) as result:
                homepage = result.read().decode()
            script = re.search(r'src="([^" ]+\.js)"', homepage)
            if script is None or topology["name"] != model.layout.name:
                raise AssertionError(
                    "Installed Graph did not expose the model and web assets"
                )
            with urlopen(server.url + script.group(1), timeout=5) as result:
                if result.status != 200 or not result.read():
                    raise AssertionError("Installed Graph JavaScript is missing")
        subprocess.run(["fr-graph", "--help"], check=True, capture_output=True)
        evidence["graph"] = {
            "model": topology["name"],
            "packaged_web": True,
            "cli": True,
        }
        from fly_ruler_std.runtime import plot

        view = plot.View(columns=1)
        view.panel("acceptance").line("sample", x=[0, 1], y=[2, 3])
        with plot.start(view, open_browser=False) as plot_server:
            with urlopen(plot_server.url + "/api/view", timeout=5) as result:
                plot_description = json.load(result)
            with urlopen(
                plot_server.url + "/api/series?id=sample", timeout=5
            ) as result:
                plot_bytes = result.read()
            with urlopen(plot_server.url, timeout=5) as result:
                plot_html = result.read().decode()
            plot_script = re.search(r'src="([^" ]+\.js)"', plot_html)
            if (
                plot_script is None
                or plot_description["curves"]["sample"]["points"] != 2
                or len(plot_bytes) != 32
            ):
                raise AssertionError("Installed Plot data or web assets missing")
            with urlopen(plot_server.url + plot_script.group(1), timeout=5) as result:
                if not result.read():
                    raise AssertionError("Installed Plot JavaScript missing")
        evidence["plot"] = {"packaged_web": True, "binary_xy": True, "cli": False}
        import fly_ruler_docs as docs

        static = Path(str(importlib.resources.files("fly_ruler_docs") / "_static"))
        with docs.start(open_browser=False) as docs_server:
            for page in (
                "/",
                "/start/",
                "/guide/",
                "/guide/handbooks",
                "/guide/components/ros2/generate",
                "/examples/",
                "/api/",
                "/reference/",
                "/reference/errors/",
                "/api/docs/server",
            ):
                with urlopen(docs_server.url + page, timeout=5) as response:
                    docs_html = response.read().decode()
                installed_version = importlib.metadata.version("fly-ruler")
                if (
                    f'name="fly-ruler-version" content="{installed_version}"'
                    not in docs_html
                ):
                    raise AssertionError(
                        "Docs version differs from the installed wheel"
                    )
            for missing in ("/missing-page", "/assets/missing.js"):
                try:
                    urlopen(docs_server.url + missing, timeout=5)
                except HTTPError as error:
                    if error.code != 404:
                        raise AssertionError(
                            "Docs missing resource must return 404"
                        ) from error
                else:
                    raise AssertionError(
                        "Docs must not serve the homepage for missing paths"
                    )
            docs_script = re.search(r'src="([^" ]+\.js)"', docs_html)
            docs_css = re.search(r'href="([^" ]+\.css)"', docs_html)
            if docs_script is None or docs_css is None:
                raise AssertionError("Installed Docs assets are missing")
            resource_paths = [docs_script.group(1), docs_css.group(1)]
            for pattern in ("*.woff2", "*.png", "@localSearchIndex*.js"):
                resource = next(static.rglob(pattern))
                resource_paths.append("/" + resource.relative_to(static).as_posix())
            for resource_path in resource_paths:
                with urlopen(docs_server.url + resource_path, timeout=5) as response:
                    if not response.read():
                        raise AssertionError(
                            f"Installed Docs resource empty: {resource_path}"
                        )
        subprocess.run(["fr-docs", "--version"], check=True, capture_output=True)
        evidence["docs"] = {
            "packaged_web": True,
            "deep_pages": True,
            "reader_entries": True,
            "missing_is_404": True,
            "search_fonts_images": True,
            "version": installed_version,
            "cli": True,
        }
    if args.mode == "all":
        from fly_ruler_std.libs.linear_system import (
            controllable_canonical_form,
            ss2tf,
        )

        matrix_a, matrix_b, matrix_c, matrix_d = controllable_canonical_form(
            [1.0, 3.0], [1.0, 2.0, 4.0]
        )
        numerator, denominator = ss2tf(matrix_a, matrix_b, matrix_c, matrix_d)
        np.testing.assert_allclose(numerator[0, 0], [0.0, 1.0, 3.0])
        np.testing.assert_allclose(denominator, [1.0, 2.0, 4.0])
        evidence["ss2tf"] = {
            "numerator": numerator[0, 0].tolist(),
            "denominator": denominator.tolist(),
        }
        evidence["matrix_order"] = _matrix_order_acceptance(selected)
    if args.mode == "all" and not args.skip_native:
        casadi_model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    _system(),
                    settings=core.ModelSettings(dt=0.01, integrator="rk4"),
                    context=core.OperationContext(store=work / "codegen-artifacts"),
                ),
                target=targets.casadi,
                context=core.OperationContext(store=work / "codegen-artifacts"),
            )
        )

        native = runtime.bind(
            core.compiler.compile(
                casadi_model.program,
                target=targets.NativeTarget(),
            )
        )
        native_x = native.x.build({"Root.plant::position": [1.0]})
        native_x_next, _native_xd, _native_y, _native_effects = native.discrete_fn(
            0.0,
            native_x,
            native.xd.build(),
            native.u.build({"Root::command": [0.25]}),
            native.p.build(),
        )
        if not np.isfinite(native.to_numpy(native_x_next)).all():
            raise AssertionError("Native generated model returned non-finite output")
        from fly_ruler_std.runtime.env import CasADiEnv, CasADiVectorizedEnv

        environment_compiler_context = core.OperationContext(
            store=work / "environment-artifacts"
        )
        native_environment = CasADiEnv(
            casadi_model, context=environment_compiler_context
        )
        environment_state = native_environment.reset()
        np.testing.assert_allclose(environment_state.x, [1.0])
        np.testing.assert_allclose(environment_state.xd, [-0.25])
        environment_next, _ = native_environment.step(
            environment_state, np.array([0.25])
        )
        np.testing.assert_allclose(environment_next.x, native_x_next)
        vector_environment = CasADiVectorizedEnv(
            casadi_model, num_envs=4, context=environment_compiler_context
        )
        vector_state = vector_environment.reset()
        vector_next, _ = vector_environment.step(vector_state, np.full((4, 1), 0.25))
        np.testing.assert_allclose(vector_state.x, np.ones((4, 1)))
        np.testing.assert_allclose(vector_state.xd, np.full((4, 1), -0.25))
        np.testing.assert_allclose(
            vector_next.x, np.repeat(native_x_next[None], 4, axis=0)
        )
        evidence["standard_environments"] = {
            "numpy": "reset-step-defaults",
            "jax": "reset-step-and-vmap" if "jax" in selected else "not-selected",
            "casadi_native": "reset-step-defaults",
            "casadi_batch": 4,
        }
        evidence["native"] = "built-and-executed"
        evidence["cpp_project"] = _cpp_project_check(casadi_model, work)
        compiler_settings, compiler_options, compiler_context = (
            core.ModelSettings(),
            core.CompileOptions(),
            core.OperationContext(),
        )
        # The producer must exit before deleting its loaded DLLs on Windows.
        # Keep this cache separate from the live environment tests above.
        subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--work-dir",
                str(work),
                "--prepare-native-bundle",
            ],
            check=True,
        )
        moved = work / "relocated-native-bundle"
        (work / "native-bundle").rename(moved)
        shutil.rmtree(work / "bundle-cache")
        info = core.artifacts.open(moved).describe()
        if info.target.target != "native" or info.settings.dt != native.settings.dt:
            raise AssertionError("Relocated bundle describes the wrong target or step")
        restored = runtime.bind(moved)
        if restored.settings != native.settings:
            raise AssertionError("Native bundle changed numerical settings")
        restored_result = restored.discrete_fn(
            0.0,
            restored.x.build({"Root.plant::position": [1.0]}),
            restored.xd.build(),
            restored.u.build({"Root::command": [0.25]}),
            restored.p.default(),
        )
        np.testing.assert_allclose(restored_result.x_next, native_x_next)
        fresh = subprocess.run(
            [
                sys.executable,
                "-c",
                """
from fly_ruler_core import runtime
from fly_ruler_core import targets
import fly_ruler_core as core
import fly_ruler_core as fr
import sys, json, numpy as np

m = runtime.bind(sys.argv[1])
r = m.discrete_fn(
    0.0, m.x.build(), m.xd.build(), m.u.build({"Root::command": [0.25]}), m.p.default()
)
assert r.x_next.shape == (m.n_x,)
np.testing.assert_allclose(r.x_next, json.loads(sys.argv[2]))
""",
                str(moved),
                json.dumps(native_x_next.tolist()),
            ],
            cwd=work,
            check=True,
        )
        evidence["native_bundle"] = {
            "relocated": True,
            "target": info.target.target,
            "dt": info.settings.dt,
            "upstream_cache_removed": True,
            "fresh_process": fresh.returncode == 0,
        }
        batch_target = targets.NativeBatchTarget(batch_size=1)
        batch = runtime.bind(
            core.compiler.compile(
                casadi_model.program,
                target=batch_target,
                context=compiler_context,
            )
        )
        batch_saved = core.artifacts.save(
            batch.target_program, output_dir=work / "batch-bundle"
        )
        batch_restored = runtime.bind(batch_saved)
        batch_result = batch_restored.discrete_fn(
            np.array(0.0),
            batch_restored.x.build(),
            batch_restored.xd.build(),
            batch_restored.u.build(),
            batch_restored.p.default(),
        )
        if batch_result.x_next.shape != (1, batch.n_x):
            raise AssertionError("Batch size one lost its batch axis")
        evidence["batch_bundle"] = "batch-one-built-saved-loaded-and-executed"
    print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
