from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple

import jax
import jax.numpy as jnp
import numpy as np
import pytest
from fly_ruler_std.runtime.env import State

from fly_ruler_rl import (
    CheckpointKind,
    CheckpointManager,
    TrainingProgress,
)
from fly_ruler_rl.algorithms import ppo


class RuntimeState(NamedTuple):
    environment_state: State[jax.Array]
    actor_hidden: jax.Array
    key: jax.Array
    progress: TrainingProgress


def runtime_state() -> RuntimeState:
    return RuntimeState(
        environment_state=State(
            step_count=jnp.asarray([2, 3]),
            t=jnp.asarray([0.2, 0.3]),
            x=jnp.ones((2, 2)),
            xd=jnp.zeros((2, 0)),
            p=jnp.zeros((2, 0)),
            u=jnp.zeros((2, 1)),
            y=jnp.ones((2, 2)),
            effects=jnp.zeros((2, 0)),
        ),
        actor_hidden=jnp.ones((2, 4)),
        key=jax.random.key(7),
        progress=TrainingProgress(3, 24, 1.5),
    )


def train_state(key: jax.Array, observation_dim: int = 2) -> ppo.PPOTrainState:
    return ppo.create_train_state(
        key,
        actor_obs_dim=observation_dim,
        critic_obs_dim=observation_dim,
        action_dim=1,
        hidden_dim=8,
        num_blocks=1,
    )


def assert_tree_equal(expected: object, actual: object) -> None:
    for expected_leaf, actual_leaf in zip(
        jax.tree.leaves(expected), jax.tree.leaves(actual), strict=True
    ):
        if isinstance(expected_leaf, jax.Array) and jnp.issubdtype(
            expected_leaf.dtype, jax.dtypes.prng_key
        ):
            np.testing.assert_array_equal(
                jax.random.key_data(actual_leaf), jax.random.key_data(expected_leaf)
            )
        else:
            np.testing.assert_array_equal(actual_leaf, expected_leaf)


def test_weights_snapshot_and_latest_round_trip(tmp_path: Path) -> None:
    state = train_state(jax.random.key(1))
    manager = CheckpointManager(tmp_path, config_sha256="a" * 64)
    weights = manager.save_weights("actor", 1, state.actor)
    assert_tree_equal(state.actor, manager.load_weights(weights, state.actor))

    runtime = runtime_state()
    snapshot = manager.save_snapshot("training", 1, state, runtime)
    restored = manager.restore_snapshot(snapshot, state, runtime)
    assert_tree_equal(state, restored.train_state)
    assert_tree_equal(runtime, restored.runtime_state)
    assert manager.latest(name="actor", kind=CheckpointKind.WEIGHTS) is not None
    assert manager.latest(name="training", kind=CheckpointKind.SNAPSHOT) is not None
    with pytest.raises(FileExistsError):
        manager.save_weights("actor", 1, state.actor)
    manager.close()


def test_snapshot_rejects_configuration_and_structure_mismatch(
    tmp_path: Path,
) -> None:
    state = train_state(jax.random.key(2))
    manager = CheckpointManager(tmp_path, config_sha256="a" * 64)
    snapshot = manager.save_snapshot("training", 0, state, runtime_state())
    manager.close()

    mismatched_config = CheckpointManager(tmp_path, config_sha256="b" * 64)
    with pytest.raises(ValueError, match="configuration"):
        mismatched_config.restore_snapshot(snapshot, state, runtime_state())
    mismatched_config.close()

    manager = CheckpointManager(tmp_path, config_sha256="a" * 64)
    with pytest.raises(ValueError, match="structure"):
        manager.restore_snapshot(
            snapshot, train_state(jax.random.key(3), observation_dim=3), runtime_state()
        )
    manager.close()


def test_checkpoint_index_rejects_type_coercion_and_duplicate_records(
    tmp_path: Path,
) -> None:
    state = train_state(jax.random.key(4))
    manager = CheckpointManager(tmp_path, config_sha256="a" * 64)
    manager.save_weights("actor", 1, state.actor)
    manager.close()

    index_path = tmp_path / "checkpoint_index.json"
    records = json.loads(index_path.read_text(encoding="utf-8"))
    records[0]["step"] = "1"
    index_path.write_text(json.dumps(records), encoding="utf-8")
    with pytest.raises(ValueError, match="step"):
        CheckpointManager(tmp_path, config_sha256="a" * 64)
