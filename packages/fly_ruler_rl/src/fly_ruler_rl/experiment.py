"""Collision-free local experiment runs with strict, portable manifests."""

from __future__ import annotations

import hashlib
import json
import platform
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from types import TracebackType
from typing import Literal, Self, cast

type JsonScalar = str | int | float | bool | None
type JsonValue = JsonScalar | list["JsonValue"] | dict[str, "JsonValue"]

_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_MANIFEST_SCHEMA_VERSION = 1


class RunStatus(str, Enum):
    """Lifecycle states persisted in ``manifest.json``."""

    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ABORTED = "aborted"


@dataclass(frozen=True)
class RunPaths:
    """All paths owned by one movable experiment run."""

    root: Path
    config: Path
    manifest: Path
    logs: Path
    checkpoints: Path
    artifacts: Path
    videos: Path

    @classmethod
    def from_root(cls, root: str | Path) -> Self:
        """Derive the fixed run layout from its root directory."""

        resolved = Path(root).resolve()
        return cls(
            root=resolved,
            config=resolved / "config.toml",
            manifest=resolved / "manifest.json",
            logs=resolved / "logs",
            checkpoints=resolved / "checkpoints",
            artifacts=resolved / "artifacts",
            videos=resolved / "videos",
        )


@dataclass(frozen=True)
class GitInfo:
    commit: str | None
    branch: str | None
    dirty: bool | None


@dataclass(frozen=True)
class ArtifactRecord:
    name: str
    path: str
    created_at: str
    metadata: dict[str, JsonValue] = field(default_factory=dict)


@dataclass
class RunManifest:
    """Typed representation of the stable manifest schema."""

    schema_version: int
    experiment: str
    tag: str
    seed: int
    status: RunStatus
    created_at: str
    updated_at: str
    source_config: str
    config_sha256: str
    git: GitInfo
    python: str
    platform: str
    packages: dict[str, str | None]
    summary: dict[str, JsonValue] = field(default_factory=dict)
    artifacts: list[ArtifactRecord] = field(default_factory=list)

    def to_json(self) -> dict[str, JsonValue]:
        """Encode only JSON-native values; every stored path remains run-relative."""

        return {
            "schema_version": self.schema_version,
            "experiment": self.experiment,
            "tag": self.tag,
            "seed": self.seed,
            "status": self.status.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "source_config": self.source_config,
            "config_sha256": self.config_sha256,
            "git": {
                "commit": self.git.commit,
                "branch": self.git.branch,
                "dirty": self.git.dirty,
            },
            "python": self.python,
            "platform": self.platform,
            "packages": dict(self.packages),
            "summary": self.summary,
            "artifacts": [
                {
                    "name": artifact.name,
                    "path": artifact.path,
                    "created_at": artifact.created_at,
                    "metadata": artifact.metadata,
                }
                for artifact in self.artifacts
            ],
        }

    @classmethod
    def from_json(cls, value: object) -> Self:
        """Decode a manifest without coercing malformed fields into valid values."""

        if not isinstance(value, dict):
            raise ValueError("run manifest must contain a JSON object")
        raw = cast(dict[object, object], value)
        try:
            schema_version = raw["schema_version"]
            experiment = raw["experiment"]
            tag = raw["tag"]
            seed = raw["seed"]
            status = raw["status"]
            created_at = raw["created_at"]
            updated_at = raw["updated_at"]
            source_config = raw["source_config"]
            config_sha256 = raw["config_sha256"]
            git_value = raw["git"]
            python_version = raw["python"]
            platform_name = raw["platform"]
            packages_value = raw["packages"]
        except KeyError as error:
            raise ValueError(
                f"run manifest is missing field {error.args[0]!r}"
            ) from error
        if schema_version != _MANIFEST_SCHEMA_VERSION:
            raise ValueError("unsupported run manifest schema version")
        if not isinstance(experiment, str) or not _SAFE_NAME.fullmatch(experiment):
            raise ValueError("run manifest experiment name is invalid")
        if not isinstance(tag, str) or not _SAFE_NAME.fullmatch(tag):
            raise ValueError("run manifest tag is invalid")
        if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
            raise ValueError("run manifest seed must be a nonnegative integer")
        if not isinstance(status, str):
            raise ValueError("run manifest status must be a string")
        try:
            run_status = RunStatus(status)
        except ValueError as error:
            raise ValueError("run manifest status is invalid") from error
        if not isinstance(created_at, str) or not isinstance(updated_at, str):
            raise ValueError("run manifest timestamps must be strings")
        if not isinstance(source_config, str) or not isinstance(config_sha256, str):
            raise ValueError("run manifest config fields must be strings")
        source_path = Path(source_config)
        if source_path.is_absolute() or ".." in source_path.parts:
            raise ValueError("run manifest source_config must be run-relative")
        if len(config_sha256) != 64 or any(
            character not in "0123456789abcdef" for character in config_sha256
        ):
            raise ValueError("run manifest config SHA-256 is invalid")
        if not isinstance(git_value, dict):
            raise ValueError("run manifest git field must be an object")
        git_raw = cast(dict[object, object], git_value)
        commit = git_raw.get("commit")
        branch = git_raw.get("branch")
        dirty = git_raw.get("dirty")
        if commit is not None and not isinstance(commit, str):
            raise ValueError("run manifest git commit must be a string or null")
        if branch is not None and not isinstance(branch, str):
            raise ValueError("run manifest git branch must be a string or null")
        if dirty is not None and not isinstance(dirty, bool):
            raise ValueError("run manifest git dirty must be a boolean or null")
        if not isinstance(python_version, str) or not isinstance(platform_name, str):
            raise ValueError("run manifest runtime fields must be strings")
        if not isinstance(packages_value, dict):
            raise ValueError("run manifest packages must be an object")
        packages: dict[str, str | None] = {}
        packages_raw = cast(dict[object, object], packages_value)
        for name, package_version in packages_raw.items():
            if not isinstance(name, str) or (
                package_version is not None and not isinstance(package_version, str)
            ):
                raise ValueError("run manifest package versions are invalid")
            packages[name] = package_version

        summary = _json_object(raw.get("summary", {}), "run manifest summary")
        artifacts_value = raw.get("artifacts", [])
        if not isinstance(artifacts_value, list):
            raise ValueError("run manifest artifacts must be an array")
        artifacts: list[ArtifactRecord] = []
        for index, artifact_value in enumerate(artifacts_value):
            if not isinstance(artifact_value, dict):
                raise ValueError(f"run manifest artifact {index} must be an object")
            artifact_raw = cast(dict[object, object], artifact_value)
            name = artifact_raw.get("name")
            path = artifact_raw.get("path")
            artifact_created_at = artifact_raw.get("created_at")
            if (
                not isinstance(name, str)
                or not _SAFE_NAME.fullmatch(name)
                or not isinstance(path, str)
                or not isinstance(artifact_created_at, str)
            ):
                raise ValueError(f"run manifest artifact {index} is invalid")
            relative_path = Path(path)
            if relative_path.is_absolute() or ".." in relative_path.parts:
                raise ValueError(f"run manifest artifact {index} path is not relative")
            artifacts.append(
                ArtifactRecord(
                    name=name,
                    path=path,
                    created_at=artifact_created_at,
                    metadata=_json_object(
                        artifact_raw.get("metadata", {}),
                        f"run manifest artifact {index} metadata",
                    ),
                )
            )
        return cls(
            schema_version=schema_version,
            experiment=experiment,
            tag=tag,
            seed=seed,
            status=run_status,
            created_at=created_at,
            updated_at=updated_at,
            source_config=source_config,
            config_sha256=config_sha256,
            git=GitInfo(commit=commit, branch=branch, dirty=dirty),
            python=python_version,
            platform=platform_name,
            packages=packages,
            summary=summary,
            artifacts=artifacts,
        )


@dataclass(frozen=True)
class Experiment:
    """Experiment identity, frozen source configuration, and output location."""

    name: str
    config_path: Path
    output_root: Path
    git_root: Path | None = None

    def __post_init__(self) -> None:
        config_path = self.config_path.resolve()
        if not _SAFE_NAME.fullmatch(self.name):
            raise ValueError(
                "experiment name must contain letters, numbers, '-' or '_'"
            )
        if not config_path.is_file():
            raise ValueError(f"experiment config does not exist: {config_path}")
        object.__setattr__(self, "config_path", config_path)
        object.__setattr__(self, "output_root", self.output_root.resolve())
        if self.git_root is not None:
            object.__setattr__(self, "git_root", self.git_root.resolve())

    def create_run(self, *, seed: int, tag: str) -> ExperimentRun:
        """Create a collision-free run and atomically freeze its configuration."""

        if isinstance(seed, bool) or seed < 0:
            raise ValueError("seed must be nonnegative")
        normalized_tag = tag.strip().replace(" ", "_")
        if not _SAFE_NAME.fullmatch(normalized_tag):
            raise ValueError("tag must contain letters, numbers, spaces, '-' or '_'")
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S_%fZ")
        paths = RunPaths.from_root(
            self.output_root
            / self.name
            / "runs"
            / f"{timestamp}_{normalized_tag}_seed{seed}"
        )
        paths.root.mkdir(parents=True, exist_ok=False)
        for directory in (
            paths.logs,
            paths.checkpoints,
            paths.artifacts,
            paths.videos,
        ):
            directory.mkdir()
        config_bytes = self.config_path.read_bytes()
        temporary_config = paths.config.with_suffix(".toml.tmp")
        temporary_config.write_bytes(config_bytes)
        # os.replace is atomic because the temporary file is in the same directory.
        temporary_config.replace(paths.config)
        packages: dict[str, str | None] = {}
        for package in ("fly-ruler-rl", "fly-ruler-core", "jax", "flax", "optax"):
            try:
                packages[package] = version(package)
            except PackageNotFoundError:
                packages[package] = None
        now = datetime.now(UTC).isoformat()
        run = ExperimentRun(
            paths=paths,
            manifest=RunManifest(
                schema_version=_MANIFEST_SCHEMA_VERSION,
                experiment=self.name,
                tag=normalized_tag,
                seed=seed,
                status=RunStatus.CREATED,
                created_at=now,
                updated_at=now,
                source_config="config.toml",
                config_sha256=hashlib.sha256(config_bytes).hexdigest(),
                git=_read_git_info(self.git_root or self.config_path.parent),
                python=sys.version,
                platform=platform.platform(),
                packages=packages,
            ),
        )
        run._write_manifest()
        return run

    def open_run(self, root: str | Path) -> ExperimentRun:
        """Open a run only when it belongs to this experiment's run directory."""

        resolved = Path(root).resolve()
        owned_root = (self.output_root / self.name / "runs").resolve()
        if not resolved.is_relative_to(owned_root):
            raise ValueError("run path is not owned by this experiment")
        return ExperimentRun.open(resolved)


@dataclass
class ExperimentRun:
    """One run, its manifest, and its explicit lifecycle transitions."""

    paths: RunPaths
    manifest: RunManifest

    @classmethod
    def open(cls, root: str | Path) -> Self:
        """Open and validate an existing run, including its frozen config hash."""

        paths = RunPaths.from_root(root)
        if not paths.config.is_file() or not paths.manifest.is_file():
            raise ValueError("run requires config.toml and manifest.json")
        try:
            raw = cast(object, json.loads(paths.manifest.read_text(encoding="utf-8")))
        except json.JSONDecodeError as error:
            raise ValueError("run manifest is invalid JSON") from error
        manifest = RunManifest.from_json(raw)
        actual_config_sha256 = hashlib.sha256(paths.config.read_bytes()).hexdigest()
        if actual_config_sha256 != manifest.config_sha256:
            raise ValueError("run config SHA-256 does not match its manifest")
        return cls(paths=paths, manifest=manifest)

    @property
    def config_sha256(self) -> str:
        return self.manifest.config_sha256

    def start(self) -> None:
        """Transition a newly created run to running."""

        if self.manifest.status is not RunStatus.CREATED:
            raise ValueError("only a created run can start")
        self._set_status(RunStatus.RUNNING)

    def complete(self, summary: dict[str, JsonValue] | None = None) -> None:
        """Finish an active run successfully and merge its final summary."""

        if self.manifest.status not in (RunStatus.CREATED, RunStatus.RUNNING):
            raise ValueError("only a created or running run can complete")
        if summary is not None:
            self.manifest.summary.update(summary)
        self._set_status(RunStatus.COMPLETED)

    def fail(self, message: str) -> None:
        """Finish an active run after an ordinary exception."""

        if self.manifest.status not in (RunStatus.CREATED, RunStatus.RUNNING):
            raise ValueError("only an active run can fail")
        self.manifest.summary["error"] = message
        self._set_status(RunStatus.FAILED)

    def abort(self, message: str) -> None:
        """Finish an active run after user interruption."""

        if self.manifest.status not in (RunStatus.CREATED, RunStatus.RUNNING):
            raise ValueError("only an active run can abort")
        self.manifest.summary["abort_reason"] = message
        self._set_status(RunStatus.ABORTED)

    def update_summary(self, values: dict[str, JsonValue]) -> None:
        """Merge summary fields and atomically persist the manifest."""

        self.manifest.summary.update(values)
        self.manifest.updated_at = datetime.now(UTC).isoformat()
        self._write_manifest()

    def register_artifact(
        self,
        name: str,
        path: str | Path,
        *,
        metadata: dict[str, JsonValue] | None = None,
    ) -> None:
        """Register a file inside this run using a portable relative path."""

        if not _SAFE_NAME.fullmatch(name):
            raise ValueError("artifact name must contain letters, numbers, '-' or '_'")
        resolved = Path(path).resolve()
        run_root = self.paths.root.resolve()
        if not resolved.is_relative_to(run_root):
            raise ValueError("artifact path must be inside the run directory")
        if not resolved.is_file():
            raise ValueError("artifact path must identify an existing file")
        self.manifest.artifacts.append(
            ArtifactRecord(
                name=name,
                path=str(resolved.relative_to(run_root)),
                created_at=datetime.now(UTC).isoformat(),
                metadata=metadata or {},
            )
        )
        self.manifest.updated_at = datetime.now(UTC).isoformat()
        self._write_manifest()

    def __enter__(self) -> Self:
        self.start()
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        del traceback
        if exception_type is None:
            if self.manifest.status is RunStatus.RUNNING:
                self.complete()
        elif exception_type is KeyboardInterrupt:
            self.abort(str(exception) if exception is not None else "interrupted")
        else:
            message = (
                f"{exception_type.__name__}: {exception}"
                if exception is not None
                else exception_type.__name__
            )
            self.fail(message)
        return False

    def _set_status(self, status: RunStatus) -> None:
        self.manifest.status = status
        self.manifest.updated_at = datetime.now(UTC).isoformat()
        self._write_manifest()

    def _write_manifest(self) -> None:
        temporary = self.paths.manifest.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(self.manifest.to_json(), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        # The temporary file shares a directory with the destination, so replacement
        # cannot expose a partially written manifest to another process.
        temporary.replace(self.paths.manifest)


def _read_git_info(root: Path) -> GitInfo:
    """Read optional Git provenance at the subprocess boundary.

    A config may intentionally live outside a Git checkout. Missing Git or a non-repo
    directory is therefore represented explicitly by ``None`` fields rather than
    making experiment creation fail.
    """

    def command(arguments: tuple[str, ...]) -> str | None:
        try:
            return subprocess.check_output(
                ("git", *arguments),
                cwd=root,
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    dirty_output = command(("status", "--short"))
    return GitInfo(
        commit=command(("rev-parse", "HEAD")),
        branch=command(("branch", "--show-current")),
        dirty=None if dirty_output is None else dirty_output != "",
    )


def _json_object(value: object, context: str) -> dict[str, JsonValue]:
    """Validate recursively typed JSON at the manifest file boundary."""

    if not isinstance(value, dict):
        raise ValueError(f"{context} must be an object")
    result: dict[str, JsonValue] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise ValueError(f"{context} keys must be strings")
        if item is None or isinstance(item, (str, int, float, bool)):
            result[key] = item
        elif isinstance(item, list):
            result[key] = _json_array(item, context)
        elif isinstance(item, dict):
            result[key] = _json_object(item, context)
        else:
            raise ValueError(f"{context} contains a non-JSON value")
    return result


def _json_array(value: list[object], context: str) -> list[JsonValue]:
    """Validate arrays paired with ``_json_object`` at the JSON boundary."""

    result: list[JsonValue] = []
    for item in value:
        if item is None or isinstance(item, (str, int, float, bool)):
            result.append(item)
        elif isinstance(item, list):
            result.append(_json_array(item, context))
        elif isinstance(item, dict):
            result.append(_json_object(item, context))
        else:
            raise ValueError(f"{context} contains a non-JSON value")
    return result
