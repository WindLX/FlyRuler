"""用 fly_stick 交互式驾驶 F-16，并把状态发送到 fly_ruler_proto。

本示例有意把 fly_stick 与 fly_ruler_proto_python 保持为可选依赖。真实手柄
加服务端运行（在 models/fr_f16 下，`just setup-stick` 用 `--with-editable`
引入两个可选依赖）：

    just setup-stick
    just example-fly-stick

无依赖冒烟测试：

    uv run python examples/fly_stick_f16.py --dry-run --no-stick --no-proto

设备与观察点：默认 profile 是 T16000M，需要一台被 Linux 识别为
/dev/input 事件的侧杆；推拉杆控制俯仰、左右压杆控制滚转、扭杆控制偏航，
扳机切换起落架，油门轴缺失时推力保持 F16InitialCondition().control[0]。终端每秒
打印一行 t、rt、tas、mach 与当前指令，rt 接近 1.00x 表示实时循环跟得上。
连接 Proto 时会打印 aircraft_uuid，扳机翻转起落架还会发送 gear_down 与
gear_up 事件。用 Ctrl+C 退出，未加 --no-save 时结果写进
results/fly_stick/fly_stick.parquet。

默认运行时后端是 native：先用 CasADi 后端编译模型，再经
fly_ruler_core.codegen 降级为带缓存的 C++/pybind11 扩展。调试纯 Python
运行时路径时用 ``--backend numpy`` 或 ``--backend casadi``。
"""

from __future__ import annotations

import asyncio
import importlib
import math
import signal
import time
from dataclasses import dataclass
from pathlib import Path
from types import FrameType
from typing import Annotated, Any, cast

import fly_ruler_core as fr
import numpy as np
import typer
from fly_ruler_core.runtime import NumpyArray
from fly_ruler_std.runtime.loop import (
    LoopTask,
    SimulationContext,
    make_discrete_model_task,
    run_async_realtime,
)
from fly_ruler_std.runtime.record import Recorder

from fr_f16 import (
    F16Config,
    F16InitialCondition,
    F16System,
    build_initial_state,
    build_input,
)

# WGS84 赤道半径，用于把 NED 位移换算成经纬度增量。
EARTH_RADIUS_M = 6_378_137.0
# 项目根与默认 profile 都按本文件位置解析，与工作目录无关。
PROJECT_ROOT = Path(__file__).resolve().parent.parent
# 默认 profile 描述 T16000M 的轴与按键别名，可用 --profile 换设备。
DEFAULT_PROFILE = (
    Path(__file__).resolve().parent / "fly_stick_profiles" / "t16000m.toml"
)
# 该 id 决定 Proto 服务端加载哪个可视模型。
VISUAL_MODEL_ID = "f16_fighting_falcon"


# 归一化手柄轴；油门为 None 表示该设备没有油门轴。
@dataclass(frozen=True)
class StickAxes:
    roll: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0
    throttle: float | None = None


# 目前只用到扳机，用于切换起落架。
@dataclass(frozen=True)
class StickButtons:
    trigger: bool = False


# 记录起落架状态与上一拍的扳机，用来做上升沿检测。
@dataclass
class GearToggle:
    gear_down: bool = True
    last_trigger: bool = False


# 可选依赖在真正用到时才导入，缺依赖时给出可执行的安装命令。
def _optional_import(module: str, install_hint: str) -> Any:
    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise RuntimeError(
            f"Optional dependency '{module}' is required. Run: {install_hint}"
        ) from exc


# 手柄上报值先夹到 [-1, 1]，非数值输入退回默认值。
def _clip_unit(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return float(np.clip(number, -1.0, 1.0))


# 把归一化轴映射成 [推力, 升降舵, 副翼, 方向舵] 控制向量。
def map_stick_to_command(
    axes: StickAxes,
    cfg: F16Config,
    *,
    invert_roll: bool,
    invert_pitch: bool,
    invert_rudder: bool,
    invert_throttle: bool,
    control_scale: float,
) -> np.ndarray:
    """把归一化手柄轴映射为 F-16 控制向量。"""

    limits = cfg.actuator
    # 默认取反：手柄轴正方向与舵面正方向相反，可用 --invert-* 纠正。
    roll = axes.roll if invert_roll else -axes.roll
    pitch = axes.pitch if invert_pitch else -axes.pitch
    yaw = axes.yaw if invert_rudder else -axes.yaw
    scale = float(np.clip(control_scale, 0.0, 1.0))

    throttle = None
    if axes.throttle is not None:
        throttle_axis = axes.throttle if invert_throttle else -axes.throttle
        throttle = float(np.clip((throttle_axis + 1.0) * 0.5, 0.0, 1.0))
    thrust = F16InitialCondition().control[0]
    if throttle is not None:
        thrust = limits.thrust_cmd_limit_bottom + throttle * (
            limits.thrust_cmd_limit_top - limits.thrust_cmd_limit_bottom
        )

    # 三个舵面各取上下限里较小的一侧作为对称可用行程。
    elevator_limit = min(abs(limits.ele_cmd_limit_bottom), limits.ele_cmd_limit_top)
    aileron_limit = min(abs(limits.ail_cmd_limit_bottom), limits.ail_cmd_limit_top)
    rudder_limit = min(abs(limits.rud_cmd_limit_bottom), limits.rud_cmd_limit_top)

    # 推力用杆位在上下限之间线性插值，舵面按比例缩放后再限幅。
    return np.array(
        [
            thrust,
            float(
                np.clip(pitch * elevator_limit * scale, -elevator_limit, elevator_limit)
            ),
            float(np.clip(roll * aileron_limit * scale, -aileron_limit, aileron_limit)),
            float(np.clip(yaw * rudder_limit * scale, -rudder_limit, rudder_limit)),
        ],
        dtype=float,
    )


# 按 profile 声明的别名取轴与按键；设备未连接时返回中位值。
def _read_alias_input(
    state: Any | None,
    desc: Any | None,
) -> tuple[StickAxes, StickButtons]:
    if state is None or desc is None:
        return StickAxes(), StickButtons()

    axes_by_alias = state.get_alias_axes(desc)
    buttons_by_alias = state.get_alias_buttons(desc)
    throttle_value = axes_by_alias.get("ABS_THROTTLE")
    return (
        StickAxes(
            roll=_clip_unit(axes_by_alias.get("ABS_X")),
            pitch=_clip_unit(axes_by_alias.get("ABS_Y")),
            yaw=_clip_unit(axes_by_alias.get("ABS_RZ")),
            throttle=None if throttle_value is None else _clip_unit(throttle_value),
        ),
        StickButtons(trigger=bool(buttons_by_alias.get("BTN_TRIGGER", 0))),
    )


# 把局部 NED 位移按球面近似换算成经纬高，原点由 --origin-lat/lon 给出。
def _ned_to_geodetic(
    pos_ned: np.ndarray,
    *,
    origin_lat_deg: float,
    origin_lon_deg: float,
) -> tuple[float, float, float]:
    north, east, down = (float(pos_ned[0]), float(pos_ned[1]), float(pos_ned[2]))
    lat = origin_lat_deg + math.degrees(north / EARTH_RADIUS_M)
    lon = origin_lon_deg + math.degrees(
        east / (EARTH_RADIUS_M * max(math.cos(math.radians(origin_lat_deg)), 1.0e-6))
    )
    return lat, lon, -down


# 航迹倾角 gamma 与航迹方位角 chi 都由 NED 速度分量定义。
def _flight_path_angles(vel_ned: np.ndarray) -> tuple[float, float]:
    north, east, down = (float(vel_ned[0]), float(vel_ned[1]), float(vel_ned[2]))
    horizontal = math.hypot(north, east)
    gamma = math.atan2(-down, max(horizontal, 1.0e-9))
    chi = math.atan2(east, north)
    return gamma, chi


# 把状态、反馈与诊断字典翻译成 Proto 飞机状态，并补齐派生量。
def build_proto_state(
    proto: Any,
    output: dict[str, Any],
    cfg: F16Config,
    *,
    origin_lat_deg: float,
    origin_lon_deg: float,
) -> Any:
    pos_ned = np.asarray(output["Root.eom::pos_ned"], dtype=float).reshape(3)
    vel_body = np.asarray(output["Root.eom::vel_body"], dtype=float).reshape(3)
    vel_ned = np.asarray(output["Root::clean_y"][3:6], dtype=float).reshape(3)
    quat = np.asarray(output["Root.eom::quat"], dtype=float).reshape(4)
    omega = np.asarray(output["Root.eom::omega_body"], dtype=float).reshape(3)
    control = np.asarray(output["Root::control_actual"], dtype=float).reshape(4)
    alpha = float(np.asarray(output["Root.aero::alpha"], dtype=float).reshape(-1)[0])
    beta = float(np.asarray(output["Root.aero::beta"], dtype=float).reshape(-1)[0])
    tas = float(np.asarray(output["Root.aero::tas"], dtype=float).reshape(-1)[0])
    mach = float(np.asarray(output["Root.aero::mach"], dtype=float).reshape(-1)[0])
    qbar_pa = float(
        np.asarray(output["Root.aero::qbar_pa"], dtype=float).reshape(-1)[0]
    )
    d_lef = float(np.asarray(output["Root.lef::lef"], dtype=float).reshape(-1)[0])
    # Proto 需要经纬高，模型内部只维护 NED 位置。
    lat, lon, altitude = _ned_to_geodetic(
        pos_ned, origin_lat_deg=origin_lat_deg, origin_lon_deg=origin_lon_deg
    )
    gamma, chi = _flight_path_angles(vel_ned)
    thrust_span = (
        cfg.actuator.thrust_cmd_limit_top - cfg.actuator.thrust_cmd_limit_bottom
    )
    throttle_ratio = float(
        np.clip(
            (float(control[0]) - cfg.actuator.thrust_cmd_limit_bottom) / thrust_span,
            0.0,
            1.0,
        )
    )

    # 舵面在 Proto 里按左右分开：左副翼为正，右副翼取反。
    controls = proto.ControlSurfaceState(
        aileron_left_rad=float(control[2]),
        aileron_right_rad=float(-control[2]),
        elevator_rad=float(control[1]),
        rudder_rad=float(control[3]),
        flaps_left_ratio=d_lef / 0.2,
        flaps_right_ratio=d_lef / 0.2,
        spoilers_ratio=0.0,
    )
    # Proto 的 eas 字段暂时用 tas 填充，本模型只输出真空速。
    return proto.create_aircraft_state(
        position=tuple(float(v) for v in pos_ned),
        velocity=tuple(float(v) for v in vel_body),
        attitude=proto.Attitude.from_quaternion(tuple(float(v) for v in quat)),
        angular_velocity=tuple(float(v) for v in omega),
        derived=proto.DerivedState(
            lat=lat,
            lon=lon,
            altitude=altitude,
            alpha=alpha,
            beta=beta,
            tas=tas,
            eas=tas,
            gamma=gamma,
            chi=chi,
            mach=mach,
            dynamic_pressure=qbar_pa,
        ),
        control_surfaces=controls,
        propulsors=[
            proto.PropulsorState(
                "engine",
                kind=proto.PropulsorKind.JET,
                throttle_ratio=throttle_ratio,
                thrust_newton=float(control[0]),
                index=1,
            ),
        ],
    )


# 按后端编译模型；native 走 CasADi 符号图再转 C++。
def compile_model(
    cfg: F16Config,
    dt: float,
    integrator: str,
    backend: str,
) -> Any:
    builder = F16System.build("Root", cfg)

    # native 分支打印编译耗时。
    if backend == "native":
        print(f"compiling F-16 native target (dt={dt:.6g}, integrator={integrator})...")
        program = fr.compiler.prepare(
            builder, settings=fr.ModelSettings(integrator=integrator, dt=dt)
        )
        started = time.monotonic()
        native = fr.runtime.bind(
            fr.compiler.compile(program, target=fr.targets.NativeTarget())
        )
        elapsed = time.monotonic() - started
        print(f"native module ready in {elapsed:.2f}s")
        return native

    # 其余后端直接给出 Python 运行时对象。
    print(f"compiling F-16 with {backend} backend (Python runtime)...")
    compiler_settings = fr.ModelSettings(integrator=integrator, dt=dt)
    if backend == "numpy":
        return fr.runtime.bind(
            fr.compiler.compile(
                fr.compiler.prepare(builder, settings=compiler_settings),
                target=fr.targets.numpy,
            )
        )
    if backend == "casadi":
        return fr.runtime.bind(
            fr.compiler.compile(
                fr.compiler.prepare(builder, settings=compiler_settings),
                target=fr.targets.casadi,
            )
        )
    raise ValueError(f"unsupported backend: {backend}")


# 命令行参数在这里汇总，避免异步主流程反复读全局状态。
@dataclass
class Options:
    address: str
    name: str
    hz: float
    record_hz: float
    integrator: str
    backend: str
    duration: float
    profile: Path
    logical_name: str
    origin_lat: float
    origin_lon: float
    heartbeat: float
    control_scale: float
    invert_roll: bool
    invert_pitch: bool
    invert_rudder: bool
    invert_throttle: bool
    output_dir: Path
    record_name: str
    no_save: bool
    no_stick: bool
    no_proto: bool
    dry_run: bool


# 连接侧杆：设备描述来自 profile，去抖 20 ms。
async def _open_stick(args: Options) -> tuple[Any | None, Any | None]:
    if args.no_stick:
        return None, None
    fly_stick = _optional_import("fly_stick", "just setup-stick")
    desc = fly_stick.DeviceDescription.from_toml(str(args.profile))
    pool = fly_stick.PyDevicePool(
        device_descs={args.logical_name: desc},
        debounce_seconds=0.02,
    )
    await pool.reset()
    return pool, desc


# 校验参数、编译模型、初始化状态与 Proto 客户端，然后启动实时循环。
async def main_async(args: Options) -> int:
    if args.hz <= 0 or args.record_hz <= 0:
        raise ValueError("--hz and --record-hz must be > 0")
    if args.backend not in {"native", "numpy", "casadi"}:
        raise ValueError("--backend must be native, numpy, or casadi")
    if args.integrator not in {"euler", "rk4"}:
        raise ValueError("--integrator must be euler or rk4")
    # 冒烟测试关闭硬件、Proto 与落盘，并给一个很短的时长。
    if args.dry_run:
        args.no_stick = True
        args.no_proto = True
        args.no_save = True
        if args.duration <= 0:
            args.duration = 0.05

    # 默认配置提供初值、控制与限幅，实时循环以此为起点。
    cfg = F16Config.default()
    dt = 1.0 / args.hz
    model = compile_model(cfg, dt, args.integrator, args.backend)
    x = build_initial_state(model, cfg)
    xd = model.xd.build()
    p = model.p.default()
    command = np.asarray(F16InitialCondition().control, dtype=float)
    u = build_input(model, command)
    # 先算一次稳态输出，用于 Proto 初值与记录清零。
    _, _, y0, effects0 = model.continuous_fn(0.0, x, xd, u, p)
    output = {
        **model.x.read(x, by="path"),
        **model.y.read(y0, by="path"),
        **model.effects.read(effects0, by="path"),
    }

    proto = None
    client = None
    # 未禁用 Proto 时建立客户端并推送初始状态。
    if not args.no_proto:
        proto = _optional_import("fly_ruler_proto_python", "just setup-stick")
        initial_state = build_proto_state(
            proto,
            output,
            cfg,
            origin_lat_deg=args.origin_lat,
            origin_lon_deg=args.origin_lon,
        )
        client = proto.FlyRulerClient(
            args.address,
            args.name,
            initial_state=initial_state,
            toml_config=(
                f"[aircraft]\nmodel='{VISUAL_MODEL_ID}'\nrole='stick_closed_loop'"
            ),
            heartbeat_interval_secs=args.heartbeat,
        )
        print(f"connected: aircraft_uuid={client.aircraft_uuid}")

    # 上下文保存实时循环共享的状态、输入、输出与记录器。
    recorder = Recorder(model, args.output_dir)
    ctx = SimulationContext(dt=dt)
    ctx.state.update(
        {"x": x, "xd": xd, "u": u, "p": p, "y": y0, "effects": np.zeros(0)}
    )
    ctx.data.update({"command": command, "output": output})
    pool = None
    desc = None
    gear = GearToggle()

    # Ctrl+C 与 SIGTERM 都转成上下文停止请求，保证 finally 能落盘。
    def stop(signum: int, _frame: FrameType | None) -> None:
        ctx.request_stop(f"signal {signum}")

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    # 单调时钟用于计算实时倍率。
    wall_start = time.monotonic()

    # input：取最新手柄帧，映射成控制并刷新 u。
    def input_task(task_ctx: SimulationContext) -> None:
        state = None if pool is None else pool.fetch_nowait().get(args.logical_name)
        axes, buttons = _read_alias_input(state, desc)
        command = map_stick_to_command(
            axes,
            cfg,
            invert_roll=args.invert_roll,
            invert_pitch=args.invert_pitch,
            invert_rudder=args.invert_rudder,
            invert_throttle=args.invert_throttle,
            control_scale=args.control_scale,
        )
        task_ctx.data["buttons"] = buttons
        task_ctx.data["command"] = command
        task_ctx.state["u"] = build_input(model, command)

    # output：读取输出、推送 Proto，并按扳机边沿切换起落架。
    def output_task(task_ctx: SimulationContext) -> None:
        output = {
            **model.x.read(np.asarray(task_ctx.state["x"], dtype=float), by="path"),
            **model.y.read(np.asarray(task_ctx.state["y"], dtype=float), by="path"),
            **model.effects.read(
                np.asarray(task_ctx.state["effects"], dtype=float), by="path"
            ),
        }
        task_ctx.data["output"] = output
        buttons = cast(StickButtons, task_ctx.data["buttons"])
        if client is not None and proto is not None:
            wall_ts = time.time()
            client.update_state(
                build_proto_state(
                    proto,
                    output,
                    cfg,
                    origin_lat_deg=args.origin_lat,
                    origin_lon_deg=args.origin_lon,
                ),
                timestamp=wall_ts,
            )
            if buttons.trigger and not gear.last_trigger:
                gear.gear_down = not gear.gear_down
                event_name = (
                    "flyruler.control.gear_down"
                    if gear.gear_down
                    else "flyruler.control.gear_up"
                )
                client.create_event(event_name, timestamp=wall_ts)
                print(f"sent {event_name}")
            gear.last_trigger = buttons.trigger

    # record：按 record_hz 抽样写入记录器。
    def record_task(task_ctx: SimulationContext) -> None:
        recorder.record(
            task_ctx.step,
            task_ctx.time,
            x=np.asarray(task_ctx.state["x"], dtype=float),
            xd=np.asarray(task_ctx.state["xd"], dtype=float),
            y=np.asarray(task_ctx.state["y"], dtype=float),
            u=np.asarray(task_ctx.state["u"], dtype=float),
            effect=np.asarray(task_ctx.state["effects"], dtype=float),
        )

    # status：每秒打印一行进度，方便无界面时判断仿真是否健康。
    def status_task(task_ctx: SimulationContext) -> None:
        output = cast(dict[str, NumpyArray], task_ctx.data["output"])
        realtime_factor = task_ctx.time / max(time.monotonic() - wall_start, 1.0e-9)
        print(
            f"t={task_ctx.time:.1f}s rt={realtime_factor:.2f}x "
            f"tas={float(np.asarray(output['Root.aero::tas']).reshape(-1)[0]):.1f} "
            f"mach={float(np.asarray(output['Root.aero::mach']).reshape(-1)[0]):.3f} "
            f"cmd={np.array2string(np.asarray(task_ctx.data['command']), precision=3)}"
        )

    # 任务按依赖串联：input → aircraft → output，record 与 status 挂在后面。
    tasks = [
        LoopTask("input", input_task, args.hz, stage="input"),
        make_discrete_model_task(
            model, name="aircraft", rate_hz=args.hz, wait_for=("input",)
        ),
        LoopTask("output", output_task, args.hz, stage="io", wait_for=("aircraft",)),
        LoopTask(
            "record",
            record_task,
            args.record_hz,
            stage="record",
            wait_for=("aircraft",),
        ),
        LoopTask(
            "status",
            status_task,
            1.0,
            stage="record",
            order=1,
            wait_for=("output",),
        ),
    ]

    try:
        pool, desc = await _open_stick(args)
        await run_async_realtime(
            ctx, tasks, duration=None if args.duration <= 0 else args.duration
        )
    finally:
        if not args.no_save and recorder.samples:
            recorder.save(args.record_name)
        if pool is not None:
            await pool.stop()
        if client is not None:
            client.close()

    print("closed.")
    return 0


# Typer 入口；默认参数面向真实硬件，--dry-run 用于无硬件冒烟。
def main(
    address: str = "127.0.0.1:18002",
    name: str = "FlyRulerF16Stick",
    # 120 Hz 控制回路配 60 Hz 记录，兼顾手感与实时余量。
    hz: float = 120.0,
    record_hz: float = 60.0,
    integrator: str = "rk4",
    backend: str = "native",
    duration: float = 0.0,
    profile: Path = DEFAULT_PROFILE,
    logical_name: str = "stick",
    # 原点默认取上海虹桥附近经纬度，只影响 Proto 的经纬映射。
    origin_lat: float = 31.1434,
    origin_lon: float = 121.8052,
    heartbeat: float = 1.0,
    control_scale: float = 1.0,
    invert_roll: Annotated[bool, typer.Option("--invert-roll")] = False,
    invert_pitch: Annotated[bool, typer.Option("--invert-pitch")] = False,
    invert_rudder: Annotated[bool, typer.Option("--invert-rudder")] = False,
    invert_throttle: Annotated[bool, typer.Option("--invert-throttle")] = False,
    output_dir: Path = Path("results/fly_stick"),
    record_name: str = "fly_stick",
    no_save: Annotated[bool, typer.Option("--no-save")] = False,
    no_stick: Annotated[bool, typer.Option("--no-stick")] = False,
    no_proto: Annotated[bool, typer.Option("--no-proto")] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> int:
    """运行 F-16 实时手柄仿真。"""
    return asyncio.run(
        main_async(
            Options(
                address=address,
                name=name,
                hz=hz,
                record_hz=record_hz,
                integrator=integrator,
                backend=backend,
                duration=duration,
                profile=profile,
                logical_name=logical_name,
                origin_lat=origin_lat,
                origin_lon=origin_lon,
                heartbeat=heartbeat,
                control_scale=control_scale,
                invert_roll=invert_roll,
                invert_pitch=invert_pitch,
                invert_rudder=invert_rudder,
                invert_throttle=invert_throttle,
                output_dir=output_dir,
                record_name=record_name,
                no_save=no_save,
                no_stick=no_stick,
                no_proto=no_proto,
                dry_run=dry_run,
            )
        )
    )


if __name__ == "__main__":
    typer.run(main)
