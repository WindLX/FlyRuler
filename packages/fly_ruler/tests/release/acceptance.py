from __future__ import annotations

import argparse
import importlib.resources
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np


def _system():
    import fly_ruler_core as fr

    @fr.block
    def Plant():
        command = fr.input("command", 1)
        position = fr.state("position", 1)
        memory = fr.dstate("memory", 1)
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


def _rollout(fr, backend, system, work: Path, persist: bool):
    from fly_ruler_std.runtime.record import Loader, Recorder

    cache = work / "artifacts"
    spec_args = {"dt": 0.01, "integrator": "rk4"}
    if persist:
        spec_args["artifact_dir"] = cache
    model = fr.Compiler(fr.CompilerSpec(**spec_args)).compile(system, target=backend)
    if persist and model.artifact is None:
        raise AssertionError("Compiler did not publish an artifact")

    x = model.x.build({"Root.plant::position": [1.0]})
    xd = model.xd.build()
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


def _free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _templates(directory):
    return [
        item
        for child in directory.iterdir()
        for item in ([child] if child.is_file() else _templates(child))
        if item.name.endswith(".jinja2")
    ]


def _cpp_project_check(model, work: Path) -> dict[str, object]:
    import fly_ruler_core as fr

    project_name = "flyruler_release_acceptance"
    output_dir = work / "cpp-project"
    project = fr.Compiler(fr.CompilerSpec(cache_policy="off")).export(
        model,
        target=fr.targets.CppTarget(project_name=project_name),
        output_dir=output_dir,
    )
    build_dir = output_dir / "build"
    subprocess.run(["cmake", "-S", str(output_dir), "-B", str(build_dir)], check=True)
    subprocess.run(
        ["cmake", "--build", str(build_dir), "--config", "Release"], check=True
    )
    smoke_name = project_name + "_smoke" + (".exe" if os.name == "nt" else "")
    smoke_path = next(
        path
        for path in (
            build_dir / smoke_name,
            build_dir / "Release" / smoke_name,
            output_dir / smoke_name,
        )
        if path.is_file()
    )
    result = subprocess.run(
        [str(smoke_path)], check=True, capture_output=True, text=True
    )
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
    expected_x, _expected_xd, expected_y, _expected_effects = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.build()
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


def _request(url: str, payload: dict[str, object] | None = None):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            body = response.read()
            return response.status, response.headers.get("Content-Type", ""), body
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("Content-Type", ""), error.read()


def _server_evidence(
    command: list[str], port: int, requests: list[tuple[str, dict[str, object] | None]]
):
    process = subprocess.Popen(
        command, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT
    )
    base = f"http://127.0.0.1:{port}"
    last_error = None
    try:
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Server exited with status {process.returncode}")
            try:
                health = _request(f"{base}/api/health")
                if health[0] == 200:
                    break
            except (OSError, urllib.error.URLError) as error:
                last_error = error
                time.sleep(0.2)
        else:
            raise TimeoutError(f"Server did not become ready: {last_error}")
        evidence = []
        for endpoint, payload in requests:
            status, content_type, body = _request(f"{base}{endpoint}", payload)
            if status != 200:
                raise AssertionError(
                    f"{endpoint} returned HTTP {status}: "
                    f"{body.decode(errors='replace')}"
                )
            if "json" in content_type:
                evidence.append(json.loads(body))
            else:
                html = body.decode()
                js_asset = re.search(r"(?:src|href)=\"([^\"]+\.js)\"", html)
                if js_asset is None:
                    raise AssertionError(
                        f"{endpoint} did not reference a JavaScript bundle"
                    )
                asset_status, asset_type, asset = _request(f"{base}{js_asset.group(1)}")
                if asset_status != 200 or "javascript" not in asset_type or not asset:
                    raise AssertionError(
                        f"{endpoint} JavaScript bundle was not readable"
                    )
                evidence.append({"html": html, "frontend_bytes": len(asset)})
        return evidence
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def _tool_checks(work: Path, model, record_rows) -> dict[str, object]:
    graph = shutil.which("fr-graph")
    plot = shutil.which("fr-plot")
    if graph is None or plot is None:
        raise FileNotFoundError("fr-graph and fr-plot must be on PATH for tools mode")
    artifact_dir = work / "artifacts"
    plot_dir = work / "results"
    metadata = json.loads(
        (plot_dir / "release_acceptance_metadata.json").read_text(encoding="utf-8")
    )
    selected_column = next(
        column
        for column in metadata["columns"]
        if column.startswith("x:") and "position" in column
    )
    graph_port = _free_port()
    graph_result = _server_evidence(
        [graph, "serve", "--artifact", str(artifact_dir), "--port", str(graph_port)],
        graph_port,
        [("/api/system", None), ("/", None)],
    )
    graph_data = graph_result[0]
    if graph_data.get("name") != "Root":
        raise AssertionError("Graph API did not return the generated Root model")
    resources = graph_data.get("resources", {})
    if "Root.plant::release_asset" not in resources:
        raise AssertionError("Graph API did not expose the packaged model asset")
    graph_frontend_bytes = graph_result[1]["frontend_bytes"]

    plot_port = _free_port()
    plot_result = _server_evidence(
        [plot, "serve", "--data-dir", str(plot_dir), "--port", str(plot_port)],
        plot_port,
        [
            ("/api/catalog", None),
            ("/api/catalog/release_acceptance", None),
            (
                "/api/series/query",
                {
                    "selections": [
                        {
                            "sourceId": "release_acceptance",
                            "batch": 0,
                            "column": selected_column,
                        }
                    ]
                },
            ),
            ("/", None),
        ],
    )
    catalog = plot_result[0]
    entry = next(
        (item for item in catalog if item.get("id") == "release_acceptance"), None
    )
    if entry is None:
        raise AssertionError("Plot catalog did not list the generated Parquet file")
    structure = plot_result[1]
    columns = structure.get("columns", [])
    if selected_column not in columns:
        raise AssertionError(f"Plot structure omitted {selected_column}")
    series = plot_result[2]
    curves = series.get("series", [])
    if len(curves) != 1 or len(curves[0].get("points", [])) != 10:
        raise AssertionError(
            "Plot series query did not return ten actual Parquet samples"
        )
    expected_points = np.asarray(
        [[index * model.dt, row[0][0]] for index, row in enumerate(record_rows)]
    )
    actual_points = np.asarray(curves[0]["points"], dtype=float)
    np.testing.assert_allclose(actual_points, expected_points, rtol=0.0, atol=1e-12)
    html = plot_result[3]["html"]
    if '<div id="app"' not in html:
        raise AssertionError("Plot frontend root did not return the built application")
    return {
        "graph_system": graph_data["name"],
        "graph_asset_bytes": graph_frontend_bytes,
        "plot_file": entry["id"],
        "plot_rows": len(curves[0]["points"]),
        "frontend_bytes": plot_result[3]["frontend_bytes"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument(
        "--mode", choices=("basic", "backend", "tools", "all"), default="all"
    )
    parser.add_argument(
        "--backend", choices=("numpy", "casadi", "jax", "all"), default="all"
    )
    parser.add_argument("--skip-native", action="store_true")
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    selected = ("numpy", "casadi", "jax") if args.backend == "all" else (args.backend,)
    if "jax" in selected and args.mode in ("backend", "all"):
        os.environ.setdefault("JAX_PLATFORMS", "cpu")
        os.environ.setdefault("JAX_ENABLE_X64", "true")
        os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
    import fly_ruler_core as fr

    if "jax" in selected and args.mode in ("backend", "all"):
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
    if args.mode in ("backend", "all"):
        results = {}
        for name in selected:
            if name == "numpy":
                backend = fr.targets.numpy
            elif name == "casadi":
                backend = fr.targets.casadi
            else:
                backend = fr.targets.jax
            model, trajectory, _record_rows = _rollout(
                fr, backend, _system(), work / name, False
            )
            results[name] = {
                "steps": len(trajectory),
                "trajectory": trajectory,
            }
        if "numpy" in results:
            reference_trajectory = results["numpy"]["trajectory"]
        else:
            _numpy_model, numpy_trajectory, _numpy_record_rows = _rollout(
                fr, fr.targets.numpy, _system(), work / "reference", False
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
                fr, fr.targets.numpy, _system(), work, True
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
        model, trajectory, record_rows = _rollout(
            fr, fr.targets.numpy, _system(), work, True
        )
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
    if args.mode in ("tools", "all"):
        evidence["tools"] = _tool_checks(work, model, record_rows)
    if args.mode == "all" and not args.skip_native:
        casadi_model = fr.Compiler(
            fr.CompilerSpec(
                dt=0.01,
                integrator="rk4",
                artifact_dir=work / "codegen-artifacts",
            )
        ).compile(_system(), target=fr.targets.casadi)

        native = fr.Compiler(fr.CompilerSpec(cache_policy="off")).convert(
            casadi_model, target=fr.targets.NativeTarget()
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
        evidence["native"] = "built-and-executed"
        evidence["cpp_project"] = _cpp_project_check(casadi_model, work)
        compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
        saved = compiler.save(native, output_dir=work / "native-bundle")
        moved = work / "relocated-native-bundle"
        saved.path.rename(moved)
        shutil.rmtree(work / "codegen-artifacts")
        restored = compiler.load(moved, target=fr.targets.NativeTarget())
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
                "import fly_ruler_core as fr, sys; "
                "m=fr.Compiler.load(sys.argv[1], target=fr.targets.NativeTarget()); "
                "r=m.discrete_fn(0.,m.x.build(),m.xd.build(),"
                "m.u.build(),m.p.default()); "
                "assert r.x_next.shape == (m.n_x,)",
                str(moved),
            ],
            cwd=work,
            check=True,
        )
        evidence["native_bundle"] = {
            "relocated": True,
            "upstream_cache_removed": True,
            "fresh_process": fresh.returncode == 0,
        }
        batch_target = fr.targets.NativeBatchTarget(batch_size=1)
        batch = compiler.convert(casadi_model, target=batch_target)
        batch_saved = compiler.save(batch, output_dir=work / "batch-bundle")
        batch_restored = compiler.load(batch_saved.path, target=batch_target)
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
