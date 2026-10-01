from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

import jax
import jax.numpy as jnp

from fly_ruler_rl import (
    CheckpointKind,
    CheckpointManager,
    Experiment,
    TrainingProgress,
    TrainingSchedule,
    TrainingSession,
)
from fly_ruler_rl.algorithms import ppo


class RuntimeState(NamedTuple):
    environment_state: jax.Array
    key: jax.Array
    progress: TrainingProgress


with TemporaryDirectory() as temporary_directory:
    workspace = Path(temporary_directory)
    config_path = workspace / "config.toml"
    config_path.write_text('[experiment]\nname = "example"\n', encoding="utf-8")

    experiment = Experiment(
        name="example",
        config_path=config_path,
        output_root=workspace / "experiments",
    )
    run = experiment.create_run(seed=7, tag="documented")
    schedule = TrainingSchedule(
        total_updates=1,
        log_every=1,
        checkpoint_every=1,
    )
    train_state = ppo.create_train_state(
        jax.random.key(0),
        actor_obs_dim=3,
        critic_obs_dim=3,
        action_dim=1,
        hidden_dim=8,
        num_blocks=1,
    )
    manager = CheckpointManager(
        run.paths.checkpoints,
        config_sha256=run.config_sha256,
    )

    with run:
        with TrainingSession(
            run.paths.logs, schedule, use_tensorboard=False
        ) as session:
            progress = session.record_update(
                1,
                environment_steps=8,
                stage="ppo",
                update_seconds=0.01,
                metrics={"ppo/actor_loss": jnp.asarray(0.25)},
            )
            runtime = RuntimeState(
                environment_state=jnp.zeros((2, 3)),
                key=jax.random.key(1),
                progress=progress,
            )
            weights_path = manager.save_weights("actor", 1, train_state.actor)
            snapshot_path = manager.save_snapshot("training", 1, train_state, runtime)
            restored = manager.restore_snapshot(
                snapshot_path,
                train_state,
                RuntimeState(
                    environment_state=jnp.zeros((2, 3)),
                    key=jax.random.key(0),
                    progress=TrainingProgress(0, 0, 0.0),
                ),
            )
            run.register_artifact("actor_weights", weights_path)
        run.update_summary(
            {"restored_update": restored.runtime_state.progress.update}
        )

    latest = manager.latest(name="training", kind=CheckpointKind.SNAPSHOT)
    manager.close()
    assert latest is not None
    assert latest.step == 1
    assert run.paths.checkpoints.joinpath(latest.path).exists()
