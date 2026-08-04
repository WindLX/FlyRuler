from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from fly_ruler_rl import Experiment, ExperimentRun, RunStatus


@pytest.fixture
def experiment(tmp_path: Path) -> Experiment:
    config = tmp_path / "source.toml"
    config.write_text('[experiment]\nname = "smoke"\n', encoding="utf-8")
    return Experiment("smoke", config, tmp_path / "outputs")


def test_run_tree_manifest_and_artifact_are_portable(
    experiment: Experiment,
) -> None:
    first = experiment.create_run(seed=7, tag="unit test")
    second = experiment.create_run(seed=7, tag="unit test")

    assert first.paths.root != second.paths.root
    assert (
        first.manifest.config_sha256
        == hashlib.sha256(experiment.config_path.read_bytes()).hexdigest()
    )
    assert first.manifest.source_config == "config.toml"
    with first:
        artifact = first.paths.artifacts / "result.json"
        artifact.write_text("{}", encoding="utf-8")
        first.register_artifact("result", artifact)
        first.update_summary({"score": 1.0})

    reopened = ExperimentRun.open(first.paths.root)
    assert reopened.manifest.status is RunStatus.COMPLETED
    assert reopened.manifest.summary["score"] == 1.0
    assert reopened.manifest.artifacts[0].path == "artifacts/result.json"
    assert not first.paths.manifest.with_suffix(".json.tmp").exists()
    assert not first.paths.config.with_suffix(".toml.tmp").exists()


def test_context_records_failure_and_interrupt(experiment: Experiment) -> None:
    failed = experiment.create_run(seed=0, tag="failure")
    with pytest.raises(RuntimeError, match="boom"), failed:
        raise RuntimeError("boom")
    assert failed.manifest.status is RunStatus.FAILED

    aborted = experiment.create_run(seed=0, tag="interrupt")
    with pytest.raises(KeyboardInterrupt), aborted:
        raise KeyboardInterrupt
    assert aborted.manifest.status is RunStatus.ABORTED


def test_invalid_names_paths_and_transitions_are_rejected(
    experiment: Experiment, tmp_path: Path
) -> None:
    with pytest.raises(ValueError, match="experiment name"):
        Experiment("unsafe/name", experiment.config_path, tmp_path / "outputs")
    with pytest.raises(ValueError, match="tag"):
        experiment.create_run(seed=0, tag="unsafe/tag")
    with pytest.raises(ValueError, match="seed"):
        experiment.create_run(seed=True, tag="invalid-seed")
    with pytest.raises(ValueError, match="owned"):
        experiment.open_run(tmp_path)

    run = experiment.create_run(seed=0, tag="transition")
    with pytest.raises(ValueError, match="existing file"):
        run.register_artifact("missing", run.paths.artifacts / "missing.json")
    run.start()
    run.complete()
    with pytest.raises(ValueError, match="active"):
        run.fail("too late")


def test_open_rejects_modified_config_and_malformed_artifact(
    experiment: Experiment,
) -> None:
    modified = experiment.create_run(seed=0, tag="modified")
    modified.paths.config.write_text("changed = true\n", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        ExperimentRun.open(modified.paths.root)

    malformed = experiment.create_run(seed=0, tag="malformed")
    manifest = json.loads(malformed.paths.manifest.read_text(encoding="utf-8"))
    manifest["artifacts"] = ["silently ignoring this would hide corruption"]
    malformed.paths.manifest.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="artifact 0"):
        ExperimentRun.open(malformed.paths.root)
