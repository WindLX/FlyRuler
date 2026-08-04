from __future__ import annotations

import json
from pathlib import Path

import pytest

from fly_ruler_rl import TrainingProgress, TrainingSchedule, TrainingSession


def test_schedule_boundaries_include_final_update() -> None:
    schedule = TrainingSchedule(total_updates=5, log_every=2, checkpoint_every=3)
    assert [update for update in range(6) if schedule.should_log(update)] == [2, 4, 5]
    assert [update for update in range(6) if schedule.should_checkpoint(update)] == [
        3,
        5,
    ]
    with pytest.raises(ValueError, match="total_updates"):
        TrainingSchedule(total_updates=True)


def test_session_preserves_explicit_progress_across_resume(tmp_path: Path) -> None:
    schedule = TrainingSchedule(2)
    with TrainingSession(tmp_path, schedule, use_tensorboard=False) as session:
        first = session.record_update(
            1,
            environment_steps=8,
            stage="ppo",
            update_seconds=0.1,
            metrics={"loss": 1.0},
        )
    assert first.update == 1
    assert first.environment_steps == 8

    with TrainingSession(
        tmp_path, schedule, progress=first, use_tensorboard=False
    ) as resumed:
        final = resumed.record_update(
            2,
            environment_steps=8,
            stage="ppo",
            update_seconds=0.1,
            metrics={"loss": 0.5},
        )
    assert final.update == 2
    assert final.environment_steps == 16
    rows = [
        json.loads(line)
        for line in (tmp_path / "metrics.jsonl").read_text().splitlines()
    ]
    assert [row["step"] for row in rows] == [1, 2]


def test_session_rejects_nonconsecutive_updates(tmp_path: Path) -> None:
    with (
        TrainingSession(
            tmp_path,
            TrainingSchedule(3),
            progress=TrainingProgress(1, 8, 0.0),
            use_tensorboard=False,
        ) as session,
        pytest.raises(ValueError, match="consecutively"),
    ):
        session.record_update(
            3,
            environment_steps=8,
            stage="ppo",
            update_seconds=0.1,
            metrics={"loss": 0.5},
        )
