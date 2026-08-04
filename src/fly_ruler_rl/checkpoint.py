"""Model weight export and exact NNX training-state recovery.

There are intentionally two checkpoint formats:

* safetensors stores only named model arrays.  It is portable and suitable for
  deployment, evaluation, and transfer learning, but cannot resume an optimizer.
* Orbax snapshots store an NNX state plus an arbitrary runtime PyTree.  Restoring one
  requires templates with exactly the same structure, array shapes, and dtypes.

The index beside the checkpoint files is part of the integrity boundary.  It records
the configuration and structure hashes and is rewritten atomically after the data has
been saved.  Existing files are never overwritten.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from types import TracebackType
from typing import Literal, Self, TypedDict, cast

import jax
import jax.numpy as jnp
import orbax.checkpoint as ocp
from flax import nnx
from safetensors.flax import load_file, save_file

_SCHEMA_VERSION = 1
_SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


class CheckpointKind(str, Enum):
    """The two formats have deliberately different recovery guarantees."""

    WEIGHTS = "weights"
    SNAPSHOT = "snapshot"


@dataclass(frozen=True)
class CheckpointRecord:
    """One immutable entry in ``checkpoint_index.json``."""

    name: str
    step: int
    kind: CheckpointKind
    path: str
    created_at: str
    schema_version: int
    config_sha256: str
    structure_sha256: str

    def to_json(self) -> dict[str, str | int]:
        return {
            "name": self.name,
            "step": self.step,
            "kind": self.kind.value,
            "path": self.path,
            "created_at": self.created_at,
            "schema_version": self.schema_version,
            "config_sha256": self.config_sha256,
            "structure_sha256": self.structure_sha256,
        }

    @classmethod
    def from_json(cls, value: object) -> Self:
        """Parse an index entry strictly; corrupted JSON is never coerced."""

        if not isinstance(value, dict):
            raise ValueError("checkpoint index records must be JSON objects")
        raw = cast(dict[object, object], value)
        try:
            name = raw["name"]
            step = raw["step"]
            kind = raw["kind"]
            path = raw["path"]
            created_at = raw["created_at"]
            schema_version = raw["schema_version"]
            config_sha256 = raw["config_sha256"]
            structure_sha256 = raw["structure_sha256"]
        except KeyError as error:
            raise ValueError(
                f"checkpoint index record is missing field {error.args[0]!r}"
            ) from error

        if not isinstance(name, str) or not _SAFE_NAME.fullmatch(name):
            raise ValueError("checkpoint index record name is invalid")
        if not isinstance(step, int) or isinstance(step, bool) or step < 0:
            raise ValueError("checkpoint index record step is invalid")
        if not isinstance(kind, str):
            raise ValueError("checkpoint index record kind must be a string")
        try:
            checkpoint_kind = CheckpointKind(kind)
        except ValueError as error:
            raise ValueError("checkpoint index record kind is invalid") from error
        if not isinstance(path, str):
            raise ValueError("checkpoint index record path must be a string")
        relative_path = Path(path)
        if relative_path.is_absolute() or ".." in relative_path.parts:
            raise ValueError("checkpoint index record path must be relative")
        if not isinstance(created_at, str):
            raise ValueError("checkpoint index record timestamp must be a string")
        if schema_version != _SCHEMA_VERSION:
            raise ValueError("unsupported checkpoint index schema version")
        if not isinstance(config_sha256, str) or not _valid_sha256(config_sha256):
            raise ValueError("checkpoint index config SHA-256 is invalid")
        if not isinstance(structure_sha256, str) or not _valid_sha256(structure_sha256):
            raise ValueError("checkpoint index structure SHA-256 is invalid")

        return cls(
            name=name,
            step=step,
            kind=checkpoint_kind,
            path=path,
            created_at=created_at,
            schema_version=_SCHEMA_VERSION,
            config_sha256=config_sha256,
            structure_sha256=structure_sha256,
        )


class _SnapshotPayload(TypedDict):
    """Orbax-compatible array dictionaries; tree shape lives in the templates."""

    nnx_leaves: dict[str, object]
    runtime_leaves: dict[str, object]


@dataclass(frozen=True)
class RestoredSnapshot[TrainStateT, RuntimeStateT]:
    """Reconstructed NNX object and caller-owned runtime PyTree."""

    train_state: TrainStateT
    runtime_state: RuntimeStateT


class CheckpointManager:
    """Manage immutable checkpoints below one run's checkpoint directory."""

    def __init__(self, root_dir: str | Path, *, config_sha256: str):
        if not _valid_sha256(config_sha256):
            raise ValueError("checkpoint manager requires a lowercase SHA-256")
        self.root_dir = Path(root_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.config_sha256 = config_sha256
        self.index_path = self.root_dir / "checkpoint_index.json"
        self.records = self._read_records()
        # Weight-only users should not pay Orbax startup cost.  Snapshot methods create
        # this object lazily, and close() remains safe when Orbax was never requested.
        self._orbax: ocp.StandardCheckpointer | None = None
        self._closed = False

    def save_weights[ModuleT: nnx.Module](
        self, name: str, step: int, model: ModuleT
    ) -> Path:
        """Save named model parameters and batch statistics as safetensors."""

        path = self.root_dir / f"{name}_{step:08d}.safetensors"
        self._validate_new_checkpoint(name, step, CheckpointKind.WEIGHTS, path)

        _, state = nnx.split(model)
        arrays: dict[str, jax.Array] = {}
        for variable_path, variable in nnx.to_flat_state(state):
            if isinstance(variable, (nnx.Param, nnx.BatchStat)):
                arrays[".".join(map(str, variable_path))] = jnp.asarray(variable)
        # A weights file has no Python tree topology, so sorted dotted names plus
        # shape/dtype are its complete structural contract.
        structure_description = [
            (variable_name, tuple(value.shape), str(value.dtype))
            for variable_name, value in sorted(arrays.items())
        ]
        structure_sha256 = hashlib.sha256(
            repr(structure_description).encode()
        ).hexdigest()
        save_file(
            arrays,
            path,
            metadata={
                "schema_version": str(_SCHEMA_VERSION),
                "config_sha256": self.config_sha256,
                "structure_sha256": structure_sha256,
            },
        )
        self._append_record(name, step, CheckpointKind.WEIGHTS, path, structure_sha256)
        return path

    def load_weights[ModuleT: nnx.Module](
        self, path: str | Path, model: ModuleT
    ) -> ModuleT:
        """Load weights into the structure supplied by ``model``.

        Shape and dtype are both checked before mutating the template state.  A legacy
        safetensors file does not need to be registered in this manager's index, which
        keeps previous weight-only checkpoints usable after this API upgrade.
        """

        resolved = Path(path).resolve()
        graphdef, state = nnx.split(model)
        expected: dict[str, jax.Array] = {}
        for variable_path, variable in nnx.to_flat_state(state):
            if isinstance(variable, (nnx.Param, nnx.BatchStat)):
                expected[".".join(map(str, variable_path))] = jnp.asarray(variable)

        loaded = load_file(resolved)
        if loaded.keys() != expected.keys():
            missing = sorted(expected.keys() - loaded.keys())
            unexpected = sorted(loaded.keys() - expected.keys())
            raise ValueError(
                f"weight structure mismatch; missing={missing}, unexpected={unexpected}"
            )
        for variable_name, value in loaded.items():
            template = expected[variable_name]
            if value.shape != template.shape:
                raise ValueError(f"weight shape mismatch for {variable_name}")
            if value.dtype != template.dtype:
                raise ValueError(f"weight dtype mismatch for {variable_name}")

        # Safetensors uses dotted variable paths.  NNX expects the equivalent nested
        # pure dictionary when replacing the arrays inside State.
        nested: dict[str, object] = {}
        for variable_name, value in loaded.items():
            destination = nested
            parts = variable_name.split(".")
            for part in parts[:-1]:
                child = destination.get(part)
                if child is None:
                    child = {}
                    destination[part] = child
                if not isinstance(child, dict):
                    raise ValueError("weight path conflicts with an existing value")
                destination = cast(dict[str, object], child)
            destination[parts[-1]] = value
        nnx.replace_by_pure_dict(state, nested)
        return nnx.merge(graphdef, state)

    def save_snapshot[TrainStateT, RuntimeStateT](
        self,
        name: str,
        step: int,
        train_state: TrainStateT,
        runtime_state: RuntimeStateT,
    ) -> Path:
        """Save NNX variables and all caller-owned runtime state with Orbax."""

        path = self.root_dir / f"{name}_{step:08d}.orbax"
        self._validate_new_checkpoint(name, step, CheckpointKind.SNAPSHOT, path)

        # GraphDef describes Python object topology and is reconstructed from the
        # caller's template.  Only pure NNX State arrays belong in the snapshot.
        _, nnx_state = nnx.split(train_state)
        nnx_pure_state = nnx.to_pure_dict(nnx_state)
        payload = _numbered_snapshot_payload(nnx_pure_state, runtime_state)
        structure_sha256 = _snapshot_structure_sha256(nnx_pure_state, runtime_state)

        checkpointer = self._checkpointer()
        checkpointer.save(path, payload)
        checkpointer.wait_until_finished()
        self._append_record(name, step, CheckpointKind.SNAPSHOT, path, structure_sha256)
        return path

    def restore_snapshot[TrainStateT, RuntimeStateT](
        self,
        path: str | Path,
        train_state_template: TrainStateT,
        runtime_state_template: RuntimeStateT,
    ) -> RestoredSnapshot[TrainStateT, RuntimeStateT]:
        """Restore a snapshot using same-typed NNX and runtime templates."""

        resolved = Path(path).resolve()
        try:
            relative = str(resolved.relative_to(self.root_dir))
        except ValueError as error:
            raise ValueError(
                "snapshot must be inside this checkpoint directory"
            ) from error
        record = next(
            (current for current in self.records if current.path == relative), None
        )
        if record is None:
            raise ValueError("snapshot is not registered in this checkpoint index")
        if record.kind is not CheckpointKind.SNAPSHOT:
            raise ValueError("checkpoint is not a training snapshot")
        if record.config_sha256 != self.config_sha256:
            raise ValueError("snapshot configuration SHA-256 does not match")

        graphdef, nnx_state_template = nnx.split(train_state_template)
        nnx_pure_template = nnx.to_pure_dict(nnx_state_template)
        template_signature = _snapshot_structure_sha256(
            nnx_pure_template, runtime_state_template
        )
        if record.structure_sha256 != template_signature:
            raise ValueError("snapshot structure does not match restore template")

        # Orbax needs array-shaped templates.  The numbered dictionaries avoid relying
        # on NNX path serialization details, while JAX treedefs below reconstruct the
        # exact caller types after restore.
        payload_template = _numbered_snapshot_payload(
            nnx_pure_template, runtime_state_template
        )
        restored = cast(
            _SnapshotPayload,
            self._checkpointer().restore(resolved, payload_template),
        )
        restored_nnx_pure = _restore_numbered_tree(
            restored["nnx_leaves"], nnx_pure_template, "NNX"
        )
        restored_runtime = _restore_numbered_tree(
            restored["runtime_leaves"], runtime_state_template, "runtime"
        )

        nnx.replace_by_pure_dict(
            nnx_state_template, cast(dict[str, object], restored_nnx_pure)
        )
        return RestoredSnapshot(
            train_state=nnx.merge(graphdef, nnx_state_template),
            runtime_state=cast(RuntimeStateT, restored_runtime),
        )

    def latest(self, *, name: str, kind: CheckpointKind) -> CheckpointRecord | None:
        """Return the highest-step record for one unambiguous name/kind pair."""

        matches = [
            record
            for record in self.records
            if record.name == name and record.kind is kind
        ]
        return max(matches, key=lambda record: record.step) if matches else None

    def close(self) -> None:
        """Finish pending Orbax writes; safe to call more than once."""

        if self._closed:
            return
        if self._orbax is not None:
            self._orbax.wait_until_finished()
            self._orbax.close()
        self._closed = True

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        del exception_type, exception, traceback
        self.close()
        return False

    def _checkpointer(self) -> ocp.StandardCheckpointer:
        """Isolate the lazily-created third-party Orbax resource."""

        if self._closed:
            raise RuntimeError("checkpoint manager is closed")
        if self._orbax is None:
            self._orbax = ocp.StandardCheckpointer()
        return self._orbax

    def _validate_new_checkpoint(
        self, name: str, step: int, kind: CheckpointKind, path: Path
    ) -> None:
        if self._closed:
            raise RuntimeError("checkpoint manager is closed")
        if not _SAFE_NAME.fullmatch(name):
            raise ValueError(
                "checkpoint name must contain letters, numbers, '-' or '_'"
            )
        if isinstance(step, bool) or step < 0:
            raise ValueError("checkpoint step must be nonnegative")
        duplicate = any(
            record.name == name and record.step == step and record.kind is kind
            for record in self.records
        )
        if path.exists() or duplicate:
            raise FileExistsError(f"checkpoint already exists: {path}")

    def _append_record(
        self,
        name: str,
        step: int,
        kind: CheckpointKind,
        path: Path,
        structure_sha256: str,
    ) -> None:
        record = CheckpointRecord(
            name=name,
            step=step,
            kind=kind,
            path=str(path.resolve().relative_to(self.root_dir)),
            created_at=datetime.now(UTC).isoformat(),
            schema_version=_SCHEMA_VERSION,
            config_sha256=self.config_sha256,
            structure_sha256=structure_sha256,
        )
        self.records.append(record)
        temporary = self.index_path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(
                [current.to_json() for current in self.records],
                indent=2,
                sort_keys=True,
            ),
            encoding="utf-8",
        )
        temporary.replace(self.index_path)

    def _read_records(self) -> list[CheckpointRecord]:
        if not self.index_path.exists():
            return []
        try:
            raw: object = json.loads(self.index_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ValueError("checkpoint index is not valid JSON") from error
        if not isinstance(raw, list):
            raise ValueError("checkpoint index must contain a JSON array")
        records = [CheckpointRecord.from_json(item) for item in raw]
        identities = {(record.name, record.step, record.kind) for record in records}
        if len(identities) != len(records):
            raise ValueError("checkpoint index contains duplicate records")
        return records


def _valid_sha256(value: str) -> bool:
    return len(value) == 64 and all(
        character in "0123456789abcdef" for character in value
    )


def _numbered_snapshot_payload(
    nnx_state: object, runtime_state: object
) -> _SnapshotPayload:
    """Encode PyTree leaves with stable ordinal names understood by Orbax.

    Orbax does not create storage entries for zero-length arrays.  Those leaves are
    omitted deliberately and later supplied unchanged by the required restore
    template.  The ordinal still advances, so every stored leaf retains a bijection to
    its original JAX tree position.
    """

    nnx_leaves = jax.tree.leaves(nnx_state)
    runtime_leaves = jax.tree.leaves(runtime_state)
    return {
        "nnx_leaves": {
            f"{index:08d}": leaf
            for index, leaf in enumerate(nnx_leaves)
            if not isinstance(leaf, jax.Array) or leaf.size > 0
        },
        "runtime_leaves": {
            f"{index:08d}": leaf
            for index, leaf in enumerate(runtime_leaves)
            if not isinstance(leaf, jax.Array) or leaf.size > 0
        },
    }


def _restore_numbered_tree(
    values: dict[str, object], template: object, label: str
) -> object:
    """Rebuild a PyTree from Orbax values and the caller's structural template."""

    template_leaves, tree = jax.tree.flatten(template)
    restored_leaves: list[object] = []
    for index, template_leaf in enumerate(template_leaves):
        name = f"{index:08d}"
        if name in values:
            restored_leaves.append(values[name])
        elif isinstance(template_leaf, jax.Array) and template_leaf.size == 0:
            restored_leaves.append(template_leaf)
        else:
            raise ValueError(f"snapshot is missing {label} leaf {name}")
    if len(values) != len(restored_leaves) - sum(
        isinstance(leaf, jax.Array) and leaf.size == 0 for leaf in template_leaves
    ):
        raise ValueError(f"snapshot contains unexpected {label} leaves")
    return jax.tree.unflatten(tree, restored_leaves)


def _snapshot_structure_sha256(nnx_state: object, runtime_state: object) -> str:
    """Hash tree topology plus each leaf's shape and dtype.

    ``repr(PyTreeDef)`` is retained in schema version 1 for compatibility with
    snapshots written by the first implementation.  A future representation change
    must increment the schema instead of silently invalidating old records.
    """

    nnx_leaves, nnx_tree = jax.tree.flatten(nnx_state)
    runtime_leaves, runtime_tree = jax.tree.flatten(runtime_state)

    nnx_description = [
        (tuple(leaf.shape), str(leaf.dtype))
        if isinstance(leaf, jax.Array)
        else ((), type(leaf).__name__)
        for leaf in nnx_leaves
    ]
    runtime_description = [
        (tuple(leaf.shape), str(leaf.dtype))
        if isinstance(leaf, jax.Array)
        else ((), type(leaf).__name__)
        for leaf in runtime_leaves
    ]
    signature = (
        nnx_tree,
        nnx_description,
        runtime_tree,
        runtime_description,
    )
    return hashlib.sha256(repr(signature).encode()).hexdigest()
