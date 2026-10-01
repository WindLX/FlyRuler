"""Fly the F-16 interactively with fly_stick and stream it to fly_ruler_proto.

This example intentionally keeps fly_stick and fly_ruler_proto_python optional.
For a real joystick + server run:

    uv sync --group fly-stick
    uv run --group fly-stick python examples/fly_stick_f16.py

For a dependency-free smoke test:

    uv run python examples/fly_stick_f16.py --dry-run --no-stick --no-proto

The default runtime backend is native: the model is compiled with the CasADi
backend, then lowered to a cached C++/pybind11 extension via
fly_ruler_core.codegen.  Use ``--backend numpy`` or ``--backend casadi`` for
debugging the Python runtime path.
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
from typing import Annotated, Any

import fly_ruler_core as fr
import numpy as np
import typer
from fly_ruler_core import PyIrBuilder
from fly_ruler_std.runtime import (
    LoopTask,
    Recorder,
    SimulationContext,
    make_discrete_model_task,
    run_async_realtime,
)

from fr_f16 import F16Config, F16System, build_initial_state, build_input

EARTH_RADIUS_M = 6_378_137.0
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROFILE = (
    Path(__file__).resolve().parent / "fly_stick_profiles" / "t16000m.toml"
)
VISUAL_MODEL_ID = "f16_fighting_falcon"


@dataclass(frozen=True)
class StickAxes:
    roll: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0
    throttle: float | None = None


@dataclass(frozen=True)
class StickButtons:
    trigger: bool = False


@dataclass
class GearToggle:
    gear_down: bool = True
    last_trigger: bool = False


def _optional_import(module: str, install_hint: str) -> Any:
    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise RuntimeError(
            f"Optional dependency '{module}' is required. Run: {install_hint}"
        ) from exc


def _clip_unit(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return float(np.clip(number, -1.0, 1.0))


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
    """Map normalized stick axes to the F-16 command vector."""

    limits = cfg.limits
    roll = axes.roll if invert_roll else -axes.roll
    pitch = axes.pitch if invert_pitch else -axes.pitch
    yaw = axes.yaw if invert_rudder else -axes.yaw
    scale = float(np.clip(control_scale, 0.0, 1.0))

    throttle = None
    if axes.throttle is not None:
        throttle_axis = axes.throttle if invert_throttle else -axes.throttle
        throttle = float(np.clip((throttle_axis + 1.0) * 0.5, 0.0, 1.0))
    thrust = cfg.initial.control[0]
    if throttle is not None:
        thrust = limits.thrust_cmd_limit_bottom + throttle * (
            limits.thrust_cmd_limit_top - limits.thrust_cmd_limit_bottom
        )

    elevator_limit = min(abs(limits.ele_cmd_limit_bottom), limits.ele_cmd_limit_top)
    aileron_limit = min(abs(limits.ail_cmd_limit_bottom), limits.ail_cmd_limit_top)
    rudder_limit = min(abs(limits.rud_cmd_limit_bottom), limits.rud_cmd_limit_top)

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


def _flight_path_angles(vel_ned: np.ndarray) -> tuple[float, float]:
    north, east, down = (float(vel_ned[0]), float(vel_ned[1]), float(vel_ned[2]))
    horizontal = math.hypot(north, east)
    gamma = math.atan2(-down, max(horizontal, 1.0e-9))
    chi = math.atan2(east, north)
    return gamma, chi


def build_proto_state(
    proto: Any,
    output: dict[str, Any],
    cfg: F16Config,
    *,
    origin_lat_deg: float,
    origin_lon_deg: float,
) -> Any:
    pos_ned = np.asarray(output["Root::pos_ned"], dtype=float).reshape(3)
    vel_body = np.asarray(output["Root::vel_body"], dtype=float).reshape(3)
    vel_ned = np.asarray(output["Root::vel_ned"], dtype=float).reshape(3)
    quat = np.asarray(output["Root::quat"], dtype=float).reshape(4)
    omega = np.asarray(output["Root::omega_body"], dtype=float).reshape(3)
    control = np.asarray(output["Root::control_actual"], dtype=float).reshape(4)
    alpha = float(np.asarray(output["Root::alpha"], dtype=float).reshape(-1)[0])
    beta = float(np.asarray(output["Root::beta"], dtype=float).reshape(-1)[0])
    tas = float(np.asarray(output["Root::tas"], dtype=float).reshape(-1)[0])
    mach = float(np.asarray(output["Root::mach"], dtype=float).reshape(-1)[0])
    qbar_pa = float(np.asarray(output["Root::qbar_pa"], dtype=float).reshape(-1)[0])
    d_lef = float(np.asarray(output["Root::d_lef"], dtype=float).reshape(-1)[0])
    lat, lon, altitude = _ned_to_geodetic(
        pos_ned, origin_lat_deg=origin_lat_deg, origin_lon_deg=origin_lon_deg
    )
    gamma, chi = _flight_path_angles(vel_ned)
    thrust_span = cfg.limits.thrust_cmd_limit_top - cfg.limits.thrust_cmd_limit_bottom
    throttle_ratio = float(
        np.clip(
            (float(control[0]) - cfg.limits.thrust_cmd_limit_bottom) / thrust_span,
            0.0,
            1.0,
        )
    )

    controls = proto.ControlSurfaceState(
        aileron_left_rad=float(control[2]),
        aileron_right_rad=float(-control[2]),
        elevator_rad=float(control[1]),
        rudder_rad=float(control[3]),
        flaps_left_ratio=d_lef / 0.2,
        flaps_right_ratio=d_lef / 0.2,
        spoilers_ratio=0.0,
    )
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


def compile_model(
    cfg: F16Config,
    dt: float,
    integrator: str,
    backend: str,
) -> Any:
    builder = F16System(cfg, name="Root")
    if not isinstance(builder, PyIrBuilder):
        raise TypeError("expected top-level F-16 builder")

    if backend == "native":
        from fly_ruler_core.codegen import NativeCodegenSpec, codegen

        print(
            "compiling F-16 with CasADi for native codegen "
            f"(dt={dt:.6g}, integrator={integrator})..."
        )
        compiled = fr.Compiler(
            fr.CompilerSpec(backend=fr.backends.casadi, integrator=integrator, dt=dt)
        ).compile(builder)
        started = time.monotonic()
        native = codegen(compiled, NativeCodegenSpec(batch_size=1))
        elapsed = time.monotonic() - started
        cache_state = (
            "cached"
            if native.artifact is not None and native.artifact.cache_hit
            else "built"
        )
        print(f"native module ready: {cache_state} in {elapsed:.2f}s")
        return native

    if backend == "numpy":
        backend_obj = cast(fr.Backend[object], fr.backends.numpy)
    elif backend == "casadi":
        backend_obj = cast(fr.Backend[object], fr.backends.casadi)
    else:
        raise ValueError(f"unsupported backend: {backend}")
    if not isinstance(backend_obj, fr.Backend):
        raise RuntimeError(f"backend {backend!r} is unavailable")
    print(f"compiling F-16 with {backend} backend (Python runtime)...")
    return fr.Compiler(
        fr.CompilerSpec(backend=backend_obj, integrator=integrator, dt=dt)
    ).compile(builder)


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


async def _open_stick(args: Options) -> tuple[Any | None, Any | None]:
    if args.no_stick:
        return None, None
    fly_stick = _optional_import("fly_stick", "uv sync --group fly-stick")
    desc = fly_stick.DeviceDescription.from_toml(str(args.profile))
    pool = fly_stick.PyDevicePool(
        device_descs={args.logical_name: desc},
        debounce_seconds=0.02,
    )
    devices = await pool.reset()
    if args.logical_name not in devices:
        await pool.stop()
        raise RuntimeError(
            f"No input device matched profile '{args.profile}'. "
            "Check the profile or run with --no-stick for dry testing."
        )
    return pool, desc


async def main_async(args: Options) -> int:
    if args.hz <= 0 or args.record_hz <= 0:
        raise ValueError("--hz and --record-hz must be > 0")
    if args.backend not in {"native", "numpy", "casadi"}:
        raise ValueError("--backend must be native, numpy, or casadi")
    if args.integrator not in {"euler", "rk4"}:
        raise ValueError("--integrator must be euler or rk4")
    if args.dry_run:
        args.no_stick = True
        args.no_proto = True
        args.no_save = True
        if args.duration <= 0:
            args.duration = 0.05

    cfg = F16Config.default()
    dt = 1.0 / args.hz
    model = compile_model(cfg, dt, args.integrator, args.backend)
    x = build_initial_state(model, cfg)
    xd = model.xd.build()
    p = model.p.default()
    command = np.asarray(cfg.initial.control, dtype=float)
    u = build_input(model, command)
    _, _, y0, _ = model.continuous_fn(0.0, x, xd, u, p)
    output = model.y.read(np.asarray(y0, dtype=float), by="path")

    proto = None
    client = None
    if not args.no_proto:
        proto = _optional_import("fly_ruler_proto_python", "uv sync --group fly-stick")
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

    recorder = Recorder(model, args.output_dir)
    ctx = SimulationContext(dt=dt)
    ctx.state.update(
        {"x": x, "xd": xd, "u": u, "p": p, "y": y0, "effects": np.zeros(0)}
    )
    ctx.data.update({"command": command, "output": output})
    pool = None
    desc = None
    gear = GearToggle()

    def stop(signum: int, _frame: FrameType | None) -> None:
        ctx.request_stop(f"signal {signum}")

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    wall_start = time.monotonic()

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

    def output_task(task_ctx: SimulationContext) -> None:
        output = model.y.read(np.asarray(task_ctx.state["y"], dtype=float), by="path")
        task_ctx.data["output"] = output
        buttons = task_ctx.data["buttons"]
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

    def status_task(task_ctx: SimulationContext) -> None:
        output = task_ctx.data["output"]
        realtime_factor = task_ctx.time / max(time.monotonic() - wall_start, 1.0e-9)
        print(
            f"t={task_ctx.time:.1f}s rt={realtime_factor:.2f}x "
            f"tas={float(np.asarray(output['Root::tas']).reshape(-1)[0]):.1f} "
            f"mach={float(np.asarray(output['Root::mach']).reshape(-1)[0]):.3f} "
            f"cmd={np.array2string(np.asarray(task_ctx.data['command']), precision=3)}"
        )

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


def main(
    address: str = "127.0.0.1:18002",
    name: str = "FlyRulerF16Stick",
    hz: float = 120.0,
    record_hz: float = 60.0,
    integrator: str = "rk4",
    backend: str = "native",
    duration: float = 0.0,
    profile: Path = DEFAULT_PROFILE,
    logical_name: str = "stick",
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
    """Run the F-16 realtime stick simulation."""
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
