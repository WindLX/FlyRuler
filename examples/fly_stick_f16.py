"""Fly the F-16 interactively with fly_stick and stream it to fly_ruler_proto.

This example intentionally keeps fly_stick and fly_ruler_proto_python optional.
For a real joystick + server run:

    uv sync --group fly-stick
    uv run --group fly-stick python examples/fly_stick_f16.py

For a dependency-free smoke test:

    uv run python examples/fly_stick_f16.py --dry-run --no-stick --no-proto

The default runtime backend is native: the model is compiled with the CasADi
backend, then lowered to a cached C++/pybind11 extension via
fly_ruler_std.codegen.  Use ``--backend numpy`` or ``--backend casadi`` for
debugging the Python runtime path.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import math
import signal
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import PyIrBuilder

from fr_f16 import F16Config, F16System, build_initial_state, build_input

EARTH_RADIUS_M = 6_378_137.0
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROFILE = (
    Path(__file__).resolve().parent / "fly_stick_profiles" / "t16000m.toml"
)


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


def _throttle_ratio(value: float | None, *, invert: bool) -> float | None:
    if value is None:
        return None
    axis = value if invert else -value
    return float(np.clip((axis + 1.0) * 0.5, 0.0, 1.0))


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

    throttle = _throttle_ratio(axes.throttle, invert=invert_throttle)
    thrust = cfg.initial.control[0]
    if throttle is not None:
        thrust = limits.thrust_cmd_limit_bottom + throttle * (
            limits.thrust_cmd_limit_top - limits.thrust_cmd_limit_bottom
        )

    elevator_limit = min(abs(limits.ele_cmd_limit_bottom), limits.ele_cmd_limit_top)
    aileron_limit = min(abs(limits.ail_cmd_limit_bottom), limits.ail_cmd_limit_top)
    rudder_limit = min(abs(limits.rud_cmd_limit_bottom), limits.rud_cmd_limit_top)

    # HACK: The F-16 engine thrust is specified in lbf, but the model expects N.
    # 1 lbf = 4.4482216152605 N
    # thrust = 1000 * 4.4482216152605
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


def _thrust_to_ratio(thrust_n: float, cfg: F16Config) -> float:
    limits = cfg.limits
    span = limits.thrust_cmd_limit_top - limits.thrust_cmd_limit_bottom
    return float(np.clip((thrust_n - limits.thrust_cmd_limit_bottom) / span, 0.0, 1.0))


def build_proto_state(
    proto: Any,
    output: dict[str, Any],
    cfg: F16Config,
    *,
    origin_lat_deg: float,
    origin_lon_deg: float,
) -> Any:
    pos_ned = np.asarray(output["pos_ned"], dtype=float).reshape(3)
    vel_body = np.asarray(output["vel_body"], dtype=float).reshape(3)
    vel_ned = np.asarray(output["vel_ned"], dtype=float).reshape(3)
    quat = np.asarray(output["quat"], dtype=float).reshape(4)
    omega = np.asarray(output["omega_body"], dtype=float).reshape(3)
    control = np.asarray(output["control_actual"], dtype=float).reshape(4)
    alpha = float(np.asarray(output["alpha"], dtype=float).reshape(-1)[0])
    beta = float(np.asarray(output["beta"], dtype=float).reshape(-1)[0])
    tas = float(np.asarray(output["tas"], dtype=float).reshape(-1)[0])
    mach = float(np.asarray(output["mach"], dtype=float).reshape(-1)[0])
    qbar_pa = float(np.asarray(output["qbar_pa"], dtype=float).reshape(-1)[0])
    d_lef = float(np.asarray(output["d_lef"], dtype=float).reshape(-1)[0])
    lat, lon, altitude = _ned_to_geodetic(
        pos_ned, origin_lat_deg=origin_lat_deg, origin_lon_deg=origin_lon_deg
    )
    gamma, chi = _flight_path_angles(vel_ned)
    throttle_ratio = _thrust_to_ratio(float(control[0]), cfg)

    controls = proto.ControlSurfaceState(
        aileron_left_rad=float(control[2]),
        aileron_right_rad=float(-control[2]),
        elevator_rad=float(control[1]),
        rudder_rad=float(control[3]),
        flaps_left_ratio=d_lef / 0.2,
        flaps_right_ratio=d_lef / 0.2,
        spoilers_ratio=0.0,
    )
    custom_fields = {
        "flyruler.control.lef_rad": d_lef,
        "flyruler.engine.1.throttle_lever_ratio": throttle_ratio,
        "flyruler.airdata.mach": mach,
        "flyruler.airdata.qbar_pa": qbar_pa,
    }
    return proto.create_aircraft_state(
        position=tuple(float(v) for v in pos_ned),
        velocity=tuple(float(v) for v in vel_body),
        attitude=tuple(float(v) for v in quat),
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
        ),
        control_surfaces=controls,
        engines=[
            proto.EngineState(1, throttle_lever_ratio=throttle_ratio),
        ],
        custom_fields=custom_fields,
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
        from fly_ruler_std.codegen import CodegenConfig, codegen

        print(
            "compiling F-16 with CasADi for native codegen "
            f"(dt={dt:.6g}, integrator={integrator})..."
        )
        compiled = fr.Compiler(
            fr.CompilerSpec(backend=fr.backends.casadi, integrator=integrator, dt=dt)
        ).compile(builder)
        started = time.monotonic()
        native = codegen(compiled, CodegenConfig(batch_size=1))
        elapsed = time.monotonic() - started
        cache_state = "cached" if native.build_info.get("cached") else "built"
        print(f"native module ready: {cache_state} in {elapsed:.2f}s")
        return native

    backend_obj = {
        "numpy": fr.backends.numpy,
        "casadi": fr.backends.casadi,
    }[backend]
    print(f"compiling F-16 with {backend} backend (Python runtime)...")
    return fr.Compiler(
        fr.CompilerSpec(backend=backend_obj, integrator=integrator, dt=dt)
    ).compile(builder)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", default="127.0.0.1:18002")
    parser.add_argument("--name", default="FlyRulerF16Stick")
    parser.add_argument("--hz", type=float, default=120.0)
    parser.add_argument("--integrator", choices=["euler", "rk4"], default="rk4")
    parser.add_argument(
        "--backend",
        choices=["native", "numpy", "casadi"],
        default="native",
        help=(
            "Runtime backend. 'native' uses CasADi codegen + cached C++ and is "
            "intended for real-time MSFS streaming."
        ),
    )
    parser.add_argument("--duration", type=float, default=0.0)
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--logical-name", default="stick")
    parser.add_argument("--origin-lat", type=float, default=31.1434)
    parser.add_argument("--origin-lon", type=float, default=121.8052)
    parser.add_argument("--heartbeat", type=float, default=1.0)
    parser.add_argument("--control-scale", type=float, default=1.0)
    parser.add_argument("--invert-roll", action="store_true")
    parser.add_argument("--invert-pitch", action="store_true")
    parser.add_argument("--invert-rudder", action="store_true")
    parser.add_argument("--invert-throttle", action="store_true")
    parser.add_argument("--no-stick", action="store_true")
    parser.add_argument("--no-proto", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    argv = sys.argv[1:]
    if argv[:1] == ["--"]:
        argv = argv[1:]
    return parser.parse_args(argv)


async def _open_stick(args: argparse.Namespace) -> tuple[Any | None, Any | None]:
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


def _latest_stick_state(pool: Any | None, logical_name: str) -> Any | None:
    if pool is None:
        return None
    try:
        return pool.fetch_nowait().get(logical_name)
    except Exception:
        return None


async def main_async() -> int:
    args = parse_args()
    if args.hz <= 0:
        raise ValueError("--hz must be > 0")
    if args.dry_run:
        args.no_stick = True
        args.no_proto = True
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
    output = model.y.read(np.asarray(y0, dtype=float))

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
            toml_config="[aircraft]\nmodel='fr_f16'\nrole='stick_closed_loop'",
            heartbeat_interval_secs=args.heartbeat,
        )
        print(f"connected: aircraft_uuid={client.aircraft_uuid}")

    pool, desc = await _open_stick(args)
    gear = GearToggle()
    running = True

    def stop(_signal: int, _frame: Any) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    start = time.monotonic()
    next_tick = start
    step = 0
    try:
        while running:
            elapsed = time.monotonic() - start
            if args.duration > 0 and elapsed >= args.duration:
                break

            state = _latest_stick_state(pool, args.logical_name)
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
            u = build_input(model, command)
            step_started = time.monotonic()
            x, xd, y, _effects = model.discrete_fn(step * dt, x, xd, u, p)
            step_elapsed = time.monotonic() - step_started
            x = np.asarray(x, dtype=float)
            y = np.asarray(y, dtype=float)
            output = model.y.read(y)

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

            if step % max(int(args.hz), 1) == 0:
                sim_time = (step + 1) * dt
                realtime_factor = sim_time / max(time.monotonic() - start, 1.0e-9)
                print(
                    "t={:.2f}s sim={:.2f}s rt={:.2f}x step={:.3f}s "
                    "pos_ned={} tas={:.1f} mach={:.3f} cmd={}".format(
                        elapsed,
                        sim_time,
                        realtime_factor,
                        step_elapsed,
                        np.array2string(
                            np.asarray(output["pos_ned"]).squeeze(), precision=1
                        ),
                        float(np.asarray(output["tas"]).reshape(-1)[0]),
                        float(np.asarray(output["mach"]).reshape(-1)[0]),
                        np.array2string(command, precision=3),
                    )
                )

            step += 1
            next_tick += dt
            sleep_s = next_tick - time.monotonic()
            if sleep_s > 0:
                await asyncio.sleep(sleep_s)
            else:
                if step % max(int(args.hz), 1) == 0:
                    lag = -sleep_s
                    print(
                        "warning: simulation cannot keep real time; "
                        f"lag={lag:.3f}s. Lower --hz, use --integrator euler, "
                        "or switch to --backend native."
                    )
                next_tick = time.monotonic()
    finally:
        if pool is not None:
            await pool.stop()
        if client is not None:
            client.close()

    print("closed.")
    return 0


def main() -> int:
    return asyncio.run(main_async())


if __name__ == "__main__":
    raise SystemExit(main())
