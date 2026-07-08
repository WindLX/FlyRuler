from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import jax
import jax.numpy as jnp
import orbax.checkpoint as ocp
from flax import nnx
from safetensors.flax import load_file, save_file


@dataclass(frozen=True)
class CheckpointRecord:
    step: int
    path: str
    kind: str


class CheckpointManager:
    """Small checkpoint facade for Orbax state and safetensors model weights."""

    def __init__(self, root_dir: str | Path):
        self.root_dir = Path(root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root_dir / "checkpoints.json"
        self._orbax = ocp.StandardCheckpointer()
        self.records: list[CheckpointRecord] = []
        if self.index_path.exists():
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
            self.records = [CheckpointRecord(**item) for item in data]

    def save_pytree(self, name: str, step: int, item: Any) -> Path:
        path = self.root_dir / f"{name}_{step:08d}.orbax"
        self._orbax.save(path, item, force=True)
        self._append(step, path, "orbax")
        return path

    def restore_pytree(self, path: str | Path, abstract_item: Any | None = None) -> Any:
        if abstract_item is None:
            return self._orbax.restore(Path(path))
        return self._orbax.restore(Path(path), abstract_item)

    def save_model_safetensors(self, name: str, step: int, model: nnx.Module) -> Path:
        path = self.root_dir / f"{name}_{step:08d}.safetensors"
        _, state = nnx.split(model)
        save_file(_state_to_flat_dict(state), path)
        self._append(step, path, "safetensors")
        return path

    def load_model_safetensors(self, path: str | Path, model: nnx.Module) -> nnx.Module:
        graphdef, state = nnx.split(model)
        nnx.replace_by_pure_dict(state, _unflatten_dict(load_file(path)))
        return nnx.merge(graphdef, state)

    def latest(self, *, kind: str | None = None) -> CheckpointRecord | None:
        if kind is None:
            records = self.records
        else:
            records = [r for r in self.records if r.kind == kind]
        if not records:
            return None
        return max(records, key=lambda r: r.step)

    def close(self) -> None:
        self._orbax.wait_until_finished()
        self._orbax.close()

    def _append(self, step: int, path: Path, kind: str) -> None:
        self.records.append(CheckpointRecord(step=step, path=str(path), kind=kind))
        self.index_path.write_text(
            json.dumps([r.__dict__ for r in self.records], indent=2),
            encoding="utf-8",
        )


def _state_to_flat_dict(state: Any, sep: str = ".") -> dict[str, jax.Array]:
    result: dict[str, jax.Array] = {}
    for path, value in nnx.to_flat_state(cast(Any, state)):
        if isinstance(value, (nnx.Param, nnx.BatchStat)):
            result[sep.join(map(str, path))] = jnp.asarray(value)
    return result


def _unflatten_dict(flat: dict[str, jax.Array], sep: str = ".") -> dict[str, Any]:
    nested: dict[str, Any] = {}
    for key, value in flat.items():
        current = nested
        parts = key.split(sep)
        for part in parts[:-1]:
            current = current.setdefault(part, {})
        current[parts[-1]] = value
    return nested
