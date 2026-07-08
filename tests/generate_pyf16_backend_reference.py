"""Generate frozen backend trajectory reference data from ``pyf16``.

The regular fr_f16 tests read ``tests/data/pyf16_backend_trajectory.npz`` and do
not import the external ``pyf16`` checkout.  Re-run this script manually when
the reference scenario changes:

    uv run python tests/generate_pyf16_backend_reference.py

Set ``PYF16_PATH=/path/to/pyf16`` when the reference checkout is not at the
default sibling project path used by this workspace.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import numpy as np

DT = 0.01
SAMPLE_STEPS = np.array([0, 1, 2, 3], dtype=np.int64)
INITIAL_STATE = np.array(
    [
        0.0,  # npos ft
        0.0,  # epos ft
        10_000.0,  # altitude ft
        0.0,  # phi rad
        0.0,  # theta rad
        0.0,  # psi rad
        500.0,  # velocity ft/s
        0.0,  # alpha rad
        0.0,  # beta rad
        0.0,  # p rad/s
        0.0,  # q rad/s
        0.0,  # r rad/s
    ],
    dtype=float,
)
COMMAND = np.array([1000.0, 0.0, 0.0, 0.0], dtype=float)


def _default_pyf16_path() -> Path:
    return Path(__file__).resolve().parents[4] / "pyf16"


def _load_pyf16() -> tuple[object, Path]:
    root = Path(os.environ.get("PYF16_PATH", _default_pyf16_path()))
    src = root / "src"
    if not src.exists():
        raise FileNotFoundError(
            f"pyf16 source tree not found at {src}; set PYF16_PATH explicitly"
        )
    sys.path.insert(0, str(src))

    import pyf16

    return pyf16, root


def _plugin_dir(pyf16_root: Path, tmp: Path) -> Path:
    model_root = pyf16_root / "f16_model"
    lib_candidates = [
        model_root / "libf16_model.so",
        model_root / "build" / "libf16_model.so",
    ]
    lib = next((candidate for candidate in lib_candidates if candidate.exists()), None)
    if lib is None:
        raise FileNotFoundError(
            "could not find libf16_model.so in pyf16/f16_model or pyf16/f16_model/build"
        )

    plugin_root = tmp / "f16_model"
    plugin_root.mkdir()
    (plugin_root / "info.toml").write_text((model_root / "info.toml").read_text())
    os.symlink(lib, plugin_root / "libf16_model.so")
    return plugin_root


def main() -> None:
    pyf16, pyf16_root = _load_pyf16()

    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        plugin_root = _plugin_dir(pyf16_root, tmp)
        data_root = pyf16_root / "f16_model" / "data"

        aero_model = pyf16.AerodynamicModel(str(plugin_root))
        aero_model.install(str(data_root))
        control_limits = aero_model.load_ctrl_limits()
        init = pyf16.CoreInit(
            pyf16.State.from_list(INITIAL_STATE.tolist()),
            pyf16.Control.from_list(COMMAND.tolist()),
        )
        f16 = pyf16.PlaneBlock(
            pyf16.SolverType.RK4,
            DT,
            aero_model,
            init,
            [0.0, 0.0, 0.0],
            control_limits,
        )

        command = pyf16.Control.from_list(COMMAND.tolist())
        states: list[np.ndarray] = [INITIAL_STATE.copy()]
        controls: list[np.ndarray] = [COMMAND.copy()]
        extends: list[np.ndarray] = [np.zeros(6, dtype=float)]

        for step in range(1, int(SAMPLE_STEPS[-1]) + 1):
            output = f16.update(command, (step - 1) * DT)
            if step in SAMPLE_STEPS:
                states.append(np.asarray(output.state.to_list(), dtype=float))
                controls.append(np.asarray(output.control.to_list(), dtype=float))
                extends.append(np.asarray(output.state_extend.to_list(), dtype=float))

        f16.delete_model()
        aero_model.uninstall()

    out = Path(__file__).resolve().parent / "data" / "pyf16_backend_trajectory.npz"
    out.parent.mkdir(exist_ok=True)
    np.savez_compressed(
        out,
        source=np.array(["pyf16"], dtype=object),
        dt=np.array(DT, dtype=float),
        sample_steps=SAMPLE_STEPS,
        initial_state=INITIAL_STATE,
        command=COMMAND,
        states=np.vstack(states),
        controls=np.vstack(controls),
        state_extends=np.vstack(extends),
    )
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
