from __future__ import annotations

import csv
import json
from pathlib import Path

import jax.numpy as jnp
import numpy as np
import pytest

from fly_ruler_rl import MetricsLogger


def test_metrics_are_scalar_append_only_and_resume_monotonically(
    tmp_path: Path,
) -> None:
    with MetricsLogger(tmp_path, use_tensorboard=True) as logger:
        logger.log(
            1,
            {"train/loss": jnp.asarray(1.25), "env/success": True},
            environment_steps=32,
            stage="ppo",
            update_seconds=0.5,
            elapsed_seconds=1.0,
        )

    resumed = MetricsLogger(tmp_path, use_tensorboard=False)
    assert resumed.last_step == 1
    with pytest.raises(ValueError, match="monotonically"):
        resumed.log(
            1,
            {"train/loss": 1.0},
            environment_steps=64,
            stage="ppo",
            update_seconds=0.5,
            elapsed_seconds=2.0,
        )
    with pytest.raises(ValueError, match="scalar"):
        resumed.log(
            2,
            {"bad": jnp.ones(2)},
            environment_steps=64,
            stage="ppo",
            update_seconds=0.5,
            elapsed_seconds=2.0,
        )
    resumed.log(
        2,
        {"train/loss": np.asarray(0.75)},
        environment_steps=64,
        stage="ppo",
        update_seconds=0.5,
        elapsed_seconds=2.0,
    )
    with pytest.raises(ValueError, match="reserved"):
        resumed.log(
            3,
            {"step": 99.0},
            environment_steps=96,
            stage="ppo",
            update_seconds=0.5,
            elapsed_seconds=3.0,
        )
    resumed.close()

    json_rows = [
        json.loads(line) for line in resumed.metrics_jsonl.read_text().splitlines()
    ]
    with resumed.metrics_csv.open(encoding="utf-8", newline="") as csv_file:
        csv_rows = list(csv.DictReader(csv_file))
    assert [row["step"] for row in json_rows] == [1, 2]
    assert [int(row["step"]) for row in csv_rows] == [1, 2]
    assert list((tmp_path / "tensorboard").glob("events.out.tfevents.*"))
    with pytest.raises(RuntimeError, match="closed"):
        resumed.log(
            3,
            {"loss": 0.5},
            environment_steps=96,
            stage="ppo",
            update_seconds=0.5,
            elapsed_seconds=3.0,
        )


def test_resume_reports_corrupt_jsonl_line(tmp_path: Path) -> None:
    (tmp_path / "metrics.jsonl").write_text('{"step": 1}\nnot-json\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 2"):
        MetricsLogger(tmp_path, use_tensorboard=False)


def test_resume_rejects_nonmonotonic_history(tmp_path: Path) -> None:
    (tmp_path / "metrics.jsonl").write_text(
        '{"step": 2}\n{"step": 1}\n', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="monotonically"):
        MetricsLogger(tmp_path, use_tensorboard=False)
