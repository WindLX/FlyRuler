from __future__ import annotations

import csv
import json
import platform
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import jax
import numpy as np
import rtoml
from rich.console import Console
from rich.table import Table
from tensorboardX import SummaryWriter


def _to_python(value: Any) -> Any:
    if isinstance(value, jax.Array):
        arr = np.asarray(value)
        if arr.shape == ():
            return arr.item()
        return arr.tolist()
    if isinstance(value, np.ndarray):
        if value.shape == ():
            return value.item()
        return value.tolist()
    if isinstance(value, Mapping):
        return {str(k): _to_python(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_python(v) for v in value]
    return value


def _git_info(cwd: Path) -> dict[str, Any]:
    def run(args: list[str]) -> str | None:
        try:
            return subprocess.check_output(
                ["git", *args],
                cwd=cwd,
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    return {
        "commit": run(["rev-parse", "HEAD"]),
        "branch": run(["branch", "--show-current"]),
        "dirty": run(["status", "--short"]) not in (None, ""),
    }


def _package_versions(names: list[str]) -> dict[str, str | None]:
    versions: dict[str, str | None] = {}
    for name in names:
        try:
            versions[name] = version(name)
        except PackageNotFoundError:
            versions[name] = None
    return versions


@dataclass
class RunManifest:
    run_name: str
    created_at: str
    seed: int | None
    config_path: str | None
    git: dict[str, Any]
    python: str
    platform: str
    packages: dict[str, str | None]
    checkpoints: list[dict[str, Any]] = field(default_factory=list)


class ExperimentLogger:
    """Unified local + TensorBoard experiment logger."""

    def __init__(
        self,
        root_dir: str | Path,
        *,
        run_name: str,
        config: Mapping[str, Any] | None = None,
        seed: int | None = None,
        use_tensorboard: bool = True,
        console: Console | None = None,
    ):
        self.root_dir = Path(root_dir)
        self.run_name = run_name
        self.run_dir = self.root_dir / run_name
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.metrics_jsonl = self.run_dir / "metrics.jsonl"
        self.metrics_csv = self.run_dir / "metrics.csv"
        self.manifest_path = self.run_dir / "run_manifest.json"
        self.config_path = self.run_dir / "config.toml" if config is not None else None
        self._rows: list[dict[str, Any]] = []
        self._writer = SummaryWriter(str(self.run_dir)) if use_tensorboard else None
        self._console = console or Console()
        if config is not None:
            config_path = self.config_path
            assert config_path is not None
            config_path.write_text(rtoml.dumps(_to_python(config)), encoding="utf-8")
        self.manifest = RunManifest(
            run_name=run_name,
            created_at=datetime.now(UTC).isoformat(),
            seed=seed,
            config_path=str(self.config_path) if self.config_path is not None else None,
            git=_git_info(Path.cwd()),
            python=sys.version,
            platform=platform.platform(),
            packages=_package_versions(
                ["fly-ruler-rl", "jax", "flax", "optax", "orbax-checkpoint"]
            ),
        )
        self._write_manifest()

    def log_metrics(
        self,
        step: int,
        metrics: Mapping[str, Any],
        *,
        wall_time: float | None = None,
        show_console: bool = False,
    ) -> None:
        row = {
            "step": step,
            "time": datetime.now(UTC).isoformat(),
            **{str(k): _to_python(v) for k, v in metrics.items()},
        }
        if wall_time is not None:
            row["wall_time"] = wall_time
        self._rows.append(row)
        with self.metrics_jsonl.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        if self._writer is not None:
            for key, value in metrics.items():
                py_value = _to_python(value)
                if isinstance(py_value, (int, float, bool)):
                    self._writer.add_scalar(str(key), float(py_value), step)
            self._writer.flush()
        if show_console:
            self.print_table(step, metrics)

    def print_table(self, step: int, metrics: Mapping[str, Any]) -> None:
        table = Table(title=f"{self.run_name} step {step}")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", justify="right")
        for key, value in metrics.items():
            py_value = _to_python(value)
            if isinstance(py_value, float):
                rendered = f"{py_value:.6g}"
            else:
                rendered = str(py_value)
            table.add_row(str(key), rendered)
        self._console.print(table)

    def register_checkpoint(self, path: str | Path, step: int, **metadata: Any) -> None:
        self.manifest.checkpoints.append(
            {"step": step, "path": str(path), **_to_python(metadata)}
        )
        self._write_manifest()

    def flush(self) -> None:
        self.export_csv()
        if self._writer is not None:
            self._writer.flush()
        self._write_manifest()

    def close(self) -> None:
        self.flush()
        if self._writer is not None:
            self._writer.close()

    def export_csv(self) -> None:
        if not self._rows:
            return
        keys: list[str] = []
        for row in self._rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        with self.metrics_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(self._rows)

    def _write_manifest(self) -> None:
        self.manifest_path.write_text(
            json.dumps(
                _to_python(self.manifest.__dict__), indent=2, ensure_ascii=False
            ),
            encoding="utf-8",
        )

    def __enter__(self) -> ExperimentLogger:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        del exc_type, exc, tb
        self.close()
