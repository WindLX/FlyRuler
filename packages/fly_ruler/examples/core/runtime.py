"""编译变量视图、返回 NamedTuple 与 CasADi DM/SX/MX 的类型和执行契约。"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import casadi as ca
import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.runtime import (
    BatchModel as BatchModelRuntimeExport,
)
from fly_ruler_core.runtime import (
    BatchVariableView,
    CasadiFunctionSet,
    CasadiFunctionView,
    ModelDescription,
    StatePairInfo,
    TargetKind,
    TargetProvenance,
    VariableSpaceDescription,
    VariableView,
)
from fly_ruler_core.runtime import (
    CasadiModel as CasadiModelRuntimeExport,
)
from fly_ruler_core.runtime import (
    CompiledModel as CompiledModelRuntimeExport,
)
from fly_ruler_core.runtime import (
    NativeModel as NativeModelRuntimeExport,
)
from fly_ruler_core.runtime import (
    VariableInfo as VariableInfoRuntimeExport,
)
from fly_ruler_core.runtime.backend import (
    BuildValue,
    CasadiArray,
    CasadiDMArray,
    CasadiMXArray,
    CasadiSXArray,
    RuntimeInput,
)
from fly_ruler_core.runtime.functions import ContinuousResult, DiscreteResult


@fr.block
def SpringMass() -> None:
    """用向量状态与具名默认参数展示变量元数据和向量打包。"""
    force = fr.input("force", (1,), unit="N", description="外力")
    state = fr.state("state", (2,), unit="mixed", description="位置与速度")
    damping = 0.2
    fr.output("position", state[0], unit="m", description="位置")
    fr.effects(energy=state[0] ** 2 + state[1] ** 2)
    fr.dynamics({state: fr.math.stack([state[1], force[0] - damping * state[1]])})
    fr.constrain({state: state})


@fr.system
def SpringMassSystem() -> None:
    force = fr.input("force", (1,), unit="N")
    plant = SpringMass("plant")
    force >> plant.force
    fr.export(position=plant.position)


def run(output: Path) -> None:
    model = fr.Compiler(
        fr.CompilerSpec(integrator="rk4", dt=0.01, artifact_dir=output / "cache")
    ).compile(SpringMassSystem.build("Root"), target=fr.targets.casadi)
    assert isinstance(model, CasadiModelRuntimeExport)
    assert isinstance(model, CompiledModelRuntimeExport)
    assert fr.CompiledModel is CompiledModelRuntimeExport
    assert fr.BatchModel is BatchModelRuntimeExport
    assert fr.NativeModel is NativeModelRuntimeExport
    assert fr.CasadiModel is CasadiModelRuntimeExport
    assert fr.VariableInfo is VariableInfoRuntimeExport
    print(
        f"runtime exports: CompiledModel={CompiledModelRuntimeExport}; "
        f"BatchModel={BatchModelRuntimeExport}; "
        f"NativeModel={NativeModelRuntimeExport}; "
        f"VariableView={VariableView}; BatchVariableView={BatchVariableView}; "
        f"CasadiModel={CasadiModelRuntimeExport}"
    )

    print(
        f"x keys={model.x.keys}; names={model.x.names}; total_size={model.x.total_size}"
    )
    for info in model.x.layout_rows():
        print(
            f"{info.name}: {info.path}; dim={info.dim}; unit={info.unit}; "
            f"description={info.description}; start={info.start}; stop={info.stop}; "
            f"size={info.size}; slice={info.slice}; has_default={info.has_default}; "
            f"manifold={info.manifold}; representation={info.representation}"
        )
    state_info: VariableInfoRuntimeExport = model.x.info("Root.plant::state")
    assert model.x["Root.plant::state"] == state_info
    assert model.x.resolve(state_info.name) == [state_info.path]
    assert model.x.slice_for(state_info.path) == state_info.slice
    x = model.x.build({state_info: np.array([2.0, -0.5])})
    dm_value: CasadiDMArray = x
    casadi_value: CasadiArray = dm_value
    runtime_input: RuntimeInput[CasadiDMArray] = dm_value
    build_value: BuildValue[CasadiDMArray] = [2.0, -0.5]
    numpy_value: fr.NumpyArray = model.to_numpy(dm_value)
    x_values = model.x.read(x, by="path")
    assert np.asarray(x_values[state_info.path]).size == state_info.size
    print(
        f"build/read={x_values}; params={model.p.read(model.p.default(), by='path')}; "
        f"name-based read={model.x.read(x)}; "
        f"array contracts DM={dm_value}, CasADi={casadi_value}, "
        f"RuntimeInput={runtime_input}, BuildValue={build_value!r}, NumPy={numpy_value}"
    )
    print(
        f"model: backend={model.backend.name}; dt={model.dt}; dimensions="
        f"x={model.n_x}, xd={model.n_xd}, xdot={model.n_xdot}, "
        f"u={model.n_u}, p={model.n_p}, y={model.n_y}, effects={model.n_e}"
    )
    print(
        f"description={model.description.name}; execution_order="
        f"{model.description.execution_order}; state_pairs={model.state_pairs}; "
        f"settings=(dt={model.settings.dt}, integrator={model.settings.integrator}, "
        f"SO3 integrator={model.settings.so3_integrator}); "
        f"provenance={model.provenance}; "
        f"artifact={model.artifact}"
    )
    state_pair: StatePairInfo = model.state_pairs[0]
    space_description: VariableSpaceDescription = model.description.spaces["x"]
    reconstructed_description = ModelDescription.from_plan(
        model.inspect.raw_plan,
        name=model.description.name,
    )
    provenance: TargetProvenance = model.provenance
    target_kind: TargetKind = provenance.kind
    assert target_kind is TargetKind.PYTHON
    print(
        f"description reconstruction={reconstructed_description}; "
        f"space kind={space_description.kind}, size={space_description.total_size}, "
        f"infos={space_description.infos}; state storage={state_pair.storage}; "
        f"state tangent={state_pair.tangent}; "
        f"target={target_kind}/{provenance.backend}; "
        f"artifact key={provenance.key}; batch size={provenance.batch_size}"
    )
    print(
        f"inspection sources={model.inspect.sources}; "
        f"program_sources={model.inspect.program_sources}; "
        f"system_ir={model.inspect.system_ir}; raw_plan={model.inspect.raw_plan}; "
        f"runtime_files={model.inspect.runtime_files}; assets={model.inspect.assets}"
    )
    print(f"dump={model.dump()}")

    xd = model.xd.build()
    u = model.u.build({"Root::force": [1.5]})
    p = model.p.default()
    discrete: DiscreteResult[ca.DM] = model.discrete_fn(0.0, x, xd, u, p)
    continuous: ContinuousResult[ca.DM] = model.continuous_fn(0.0, x, xd, u, p)
    assert isinstance(discrete, DiscreteResult)
    print(
        f"DM result: x_next={discrete.x_next}, xd_next={discrete.xd_next}, "
        f"y={discrete.y}, effects={discrete.effects}; "
        f"continuous xdot={continuous.xdot}, xd_next={continuous.xd_next}, "
        f"y={continuous.y}, effects={continuous.effects}"
    )
    constrained = model.constrain_fn(0.0, x, xd, u, p)
    print(f"constrained state={constrained}")

    sx_view = model.sx
    sx_view_typed: CasadiFunctionView[CasadiSXArray] = sx_view
    sx_x = sx_view.x.build({state_info.path: ca.SX.sym("x", 2)})
    sx_x_typed: CasadiSXArray = sx_x
    sx_discrete_fn = sx_view.discrete_fn
    if sx_discrete_fn is None:
        raise RuntimeError("CasADi SX view has no discrete function")
    sx_result = sx_discrete_fn(
        0.0,
        sx_x,
        sx_view.xd.build(),
        sx_view.u.build({"Root::force": [1.5]}),
        sx_view.p.default(),
    )
    print(f"SX result: x_next={sx_result.x_next}; y={sx_result.y}")
    assert isinstance(sx_result.x_next, ca.SX)

    mx_view = model.mx
    mx_view_typed: CasadiFunctionView[CasadiMXArray] = mx_view
    mx_x = mx_view.x.build({state_info.path: ca.MX.sym("x", 2)})
    mx_x_typed: CasadiMXArray = mx_x
    mx_discrete_fn = mx_view.discrete_fn
    if mx_discrete_fn is None:
        raise RuntimeError("CasADi MX view has no discrete function")
    mx_result = mx_discrete_fn(
        0.0,
        mx_x,
        mx_view.xd.build(),
        mx_view.u.build({"Root::force": [1.5]}),
        mx_view.p.default(),
    )
    print(f"MX result: x_next={mx_result.x_next}; y={mx_result.y}")
    assert isinstance(mx_result.x_next, ca.MX)

    print(
        f"continuous_fn={model.continuous_fn}; discrete_fn={model.discrete_fn}; "
        f"constrain_fn={model.constrain_fn}; functions={model.functions}; "
        f"default_p_fn={model.functions.default_p_fn}; "
        f"param_defaults={model.param_defaults}; "
        f"compilation_report={model.compilation_report}; "
        f"function_set={model.function_set}; numeric={model.function_set.numeric}; "
        f"sx={model.function_set.sx}; mx={model.function_set.mx}; "
        f"continuous={model.function_set.continuous}; "
        f"constrain={model.function_set.constrain}; "
        f"discrete={model.function_set.discrete}"
    )
    sx_view = model.sx
    mx_view = model.mx
    for label, view in (("SX", sx_view), ("MX", mx_view)):
        print(
            f"{label} view: description={view.description.name}; "
            f"runtime={view.runtime}; "
            f"functions={view.functions}; x={view.x}; xdot={view.xdot}; xd={view.xd}; "
            f"u={view.u}; p={view.p}; y={view.y}; effects={view.effects}; "
            f"continuous_fn={view.continuous_fn}; discrete_fn={view.discrete_fn}; "
            f"constrain_fn={view.constrain_fn}; state_pairs={view.state_pairs}"
        )
    function_set: CasadiFunctionSet = model.function_set
    direct_continuous = function_set.continuous(0.0, x, xd, u, p)
    direct_constrain = function_set.constrain(0.0, x, xd, u, p)
    direct_discrete = function_set.discrete(0.0, x, xd, u, p)
    default_parameter_fn = model.functions.default_p_fn
    if default_parameter_fn is not None:
        default_parameter_value = default_parameter_fn()
        print(f"default parameter function value={default_parameter_value}")
    print(
        f"typed function set numeric={function_set.numeric}; SX={sx_view_typed}; "
        f"MX={mx_view_typed}; symbolic arrays={sx_x_typed}, {mx_x_typed}; "
        f"raw CasADi functions={direct_continuous}, {direct_constrain}, "
        f"{direct_discrete}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="展示变量向量的名称、路径、形状、元数据和 CasADi 数值/符号函数。"
    )
    parser.add_argument(
        "--output", type=Path, help="编译缓存目录；省略时自动清理临时目录。"
    )
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.output)
        return
    with TemporaryDirectory(prefix="flyruler-runtime-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
