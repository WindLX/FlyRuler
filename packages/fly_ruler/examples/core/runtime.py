"""编译变量视图、返回 NamedTuple 与 CasADi DM/SX/MX 的类型和执行契约。

运行：``python runtime.py [--output 目录]``；需要本机可用的 CasADi。
预期：依次打印 runtime 导出类型、x 的键与逐状态布局行、build/read 结果、
维度与 settings、description 重建信息、inspect 来源、dump，
以及 DM/SX/MX 三种数组下的 x_next 与 y。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import casadi as ca
import fly_ruler_core as fr
import numpy as np

# 下面这组带 RuntimeExport 后缀的别名，用来断言子模块入口与顶层入口是同一对象。
from fly_ruler_core.runtime import (
    BatchModel as BatchModelRuntimeExport,
)
from fly_ruler_core.runtime import (
    BatchVariableView,
    CasadiFunctionSet,
    CasadiFunctionView,
    ModelDescription,
    ObserveFn,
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
    # #region 04-run-1
    # 这批类型定义运行时数组契约：DM 是数值数组，SX/MX 是符号数组。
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
    # state 是长度 2 的向量：第 0 分量是位置，第 1 分量是速度。
    force = fr.input("force", (1,), unit="N", description="外力")
    state = fr.state(
        "state", (2,), default=[1.0, 0.0], unit="mixed", description="位置与速度"
    )
    damping = 0.2
    # 输出只取位置分量；effects 记录能量，用于旁路观测。
    fr.output("position", state[0], unit="m", description="位置")
    fr.effects(energy=state[0] ** 2 + state[1] ** 2)
    # #endregion 04-run-1
    # 弹簧-质量动力学：position' = velocity，velocity' = force - 阻尼*velocity。
    fr.dynamics({state: fr.math.stack([state[1], force[0] - damping * state[1]])})
    # 这里的状态约束是恒等映射，示例重点在展示 constrain 通道的存在。
    fr.constrain({state: state})


@fr.system
def SpringMassSystem() -> None:
    # 单输入单输出；系统层只做连接与导出。
    force = fr.input("force", (1,), unit="N")
    plant = SpringMass("plant")
    force >> plant.force
    fr.export(position=plant.position)


def run(output: Path) -> None:
    """编译 CasADi 模型，并逐一展示变量视图与执行契约。"""
    model = fr.Compiler(
        fr.CompilerSpec(integrator="rk4", dt=0.01, artifact_dir=output / "cache")
    ).compile(SpringMassSystem.build("Root"), target=fr.targets.casadi)
    # 这些断言固定「具体模型类型必须是公开导出别名」这一契约。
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

    # 变量视图把「命名空间」和「扁平缓冲」两套寻址方式同时暴露出来。
    print(
        f"x keys={model.x.keys}; names={model.x.names}; total_size={model.x.total_size}"
    )
    # layout_rows 按缓冲顺序列出每个状态的切片范围与元数据。
    for info in model.x.layout_rows():
        print(
            f"{info.name}: {info.path}; dim={info.dim}; unit={info.unit}; "
            f"description={info.description}; start={info.start}; stop={info.stop}; "
            f"size={info.size}; slice={info.slice}; has_default={info.has_default}; "
            f"manifold={info.manifold}; representation={info.representation}"
        )
    # 三种寻址方式应当指向同一个状态：路径、名字解析、切片。
    state_info: VariableInfoRuntimeExport = model.x.info("Root.plant::state")
    # 不传覆盖值时采用声明的默认初态；它独立于运行参数和每次推进。
    assert state_info.has_default
    np.testing.assert_allclose(model.to_numpy(model.x.build()).reshape(-1), [1.0, 0.0])
    assert model.x["Root.plant::state"] == state_info
    assert model.x.resolve(state_info.name) == [state_info.path]
    assert model.x.slice_for(state_info.path) == state_info.slice
    # build 既接受路径字符串也接受 VariableInfo，这里演示后者。
    x = model.x.build({state_info: np.array([2.0, -0.5])})
    dm_value: CasadiDMArray = x
    casadi_value: CasadiArray = dm_value
    runtime_input: RuntimeInput[CasadiDMArray] = dm_value
    build_value: BuildValue[CasadiDMArray] = [2.0, -0.5]
    numpy_value: fr.NumpyArray = model.to_numpy(dm_value)
    # read 把扁平的 DM 还原成按路径索引的字典，大小应与声明一致。
    x_values = model.x.read(x, by="path")
    assert np.asarray(x_values[state_info.path]).size == state_info.size
    print(
        f"build/read={x_values}; params={model.p.read(model.p.default(), by='path')}; "
        f"name-based read={model.x.read(x)}; "
        f"array contracts DM={dm_value}, CasADi={casadi_value}, "
        f"RuntimeInput={runtime_input}, BuildValue={build_value!r}, NumPy={numpy_value}"
    )
    # 维度元数据：x 是状态、xd 是离散状态、xdot 是导数、u 是输入、p 是参数、
    # y 是输出、effects 是旁路观测。
    print(
        f"model: backend={model.backend.name}; dt={model.dt}; dimensions="
        f"x={model.n_x}, xd={model.n_xd}, xdot={model.n_xdot}, "
        f"u={model.n_u}, p={model.n_p}, y={model.n_y}, effects={model.n_e}"
    )
    # execution_order 是块的实际求值顺序，state_pairs 描述状态与导数的配对方式。
    print(
        f"description={model.description.name}; execution_order="
        f"{model.description.execution_order}; state_pairs={model.state_pairs}; "
        f"settings=(dt={model.settings.dt}, integrator={model.settings.integrator}, "
        f"SO3 integrator={model.settings.so3_integrator}); "
        f"provenance={model.provenance}; "
        f"artifact={model.artifact}"
    )
    # 从 inspect.raw_plan 可以重建一份等价的 ModelDescription，用于离线分析。
    state_pair: StatePairInfo = model.state_pairs[0]
    space_description: VariableSpaceDescription = model.description.spaces["x"]
    reconstructed_description = ModelDescription.from_plan(
        model.inspect.raw_plan,
        name=model.description.name,
    )
    provenance: TargetProvenance = model.provenance
    target_kind: TargetKind = provenance.kind
    # 纯 Python/CasADi 路径的 provenance 类型为 PYTHON。
    assert target_kind is TargetKind.PYTHON
    print(
        f"description reconstruction={reconstructed_description}; "
        f"space kind={space_description.kind}, size={space_description.total_size}, "
        f"infos={space_description.infos}; state storage={state_pair.storage}; "
        f"state tangent={state_pair.tangent}; "
        f"target={target_kind}/{provenance.backend}; "
        # #region 04-run-2
        f"artifact key={provenance.key}; batch size={provenance.batch_size}"
    )
    # inspect 汇总编译期的源码、IR 与资源信息，dump 给出完整的模型快照。
    print(
        f"inspection sources={model.inspect.sources}; "
        f"program_sources={model.inspect.program_sources}; "
        f"system_ir={model.inspect.system_ir}; raw_plan={model.inspect.raw_plan}; "
        f"runtime_files={model.inspect.runtime_files}; assets={model.inspect.assets}"
    )
    print(f"dump={model.dump()}")

    # 数值路径：x 是 DM，返回的 DiscreteResult/ContinuousResult 也是 DM。
    xd = model.xd.build()
    u = model.u.build({"Root::force": [1.5]})
    p = model.p.default()
    # #region observe
    # 观测传入的当前状态，不计算弹簧动力学或旁路 energy effect。
    observer: ObserveFn[CasadiDMArray] = model.observe_fn
    observed = observer(0.0, x, xd, u, p)
    np.testing.assert_allclose(model.to_numpy(observed).reshape(-1), [2.0])
    symbolic_observed = model.mx.observe_fn(
        0.0, ca.MX(x), ca.MX(xd), ca.MX(u), ca.MX(p)
    )
    print(
        f"observe={observed}; symbolic={symbolic_observed}; "
        f"entry={model.function_set.observe}"
    )
    assert model.functions.observe_fn is not None
    # #endregion observe
    discrete: DiscreteResult[ca.DM] = model.discrete_fn(0.0, x, xd, u, p)
    # #endregion 04-run-2
    continuous: ContinuousResult[ca.DM] = model.continuous_fn(0.0, x, xd, u, p)
    assert isinstance(discrete, DiscreteResult)
    print(
        f"DM result: x_next={discrete.x_next}, xd_next={discrete.xd_next}, "
        f"y={discrete.y}, effects={discrete.effects}; "
        f"continuous xdot={continuous.xdot}, xd_next={continuous.xd_next}, "
        f"y={continuous.y}, effects={continuous.effects}"
    )
    # constrain_fn 单独返回约束后的状态，与离散更新的语义区分开。
    constrained = model.constrain_fn(0.0, x, xd, u, p)
    print(f"constrained state={constrained}")

    # SX 视图用于符号表达式的构建，输入可以是 ca.SX 符号而不是数值。
    sx_view = model.sx
    sx_view_typed: CasadiFunctionView[CasadiSXArray] = sx_view
    sx_x = sx_view.x.build({state_info.path: ca.SX.sym("x", 2)})
    sx_x_typed: CasadiSXArray = sx_x
    sx_discrete_fn = sx_view.discrete_fn
    if sx_discrete_fn is None:
        raise RuntimeError("CasADi SX view has no discrete function")
    # 结果仍是符号表达式，可继续参与求导或代码生成。
    sx_result = sx_discrete_fn(
        0.0,
        sx_x,
        sx_view.xd.build(),
        sx_view.u.build({"Root::force": [1.5]}),
        sx_view.p.default(),
    )
    print(f"SX result: x_next={sx_result.x_next}; y={sx_result.y}")
    assert isinstance(sx_result.x_next, ca.SX)

    # MX 视图与 SX 用法一致，适合规模化符号运算。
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

    # function_set 把数值、SX、MX 三套实现收在同一处，并保留默认参数函数。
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
    # 两个符号视图的结构应完全对称，因此放在同一个循环里打印。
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
    # 也可以绕过模型封装，直接从 function_set 调用底层 CasADi 函数。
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
    """解析参数，准备产物目录后运行示例。"""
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
