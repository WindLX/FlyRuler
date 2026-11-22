"""产物文件索引：解析版本化清单，共享闭包遍历，按消费范围验证内容。"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cached_property
from itertools import chain
from pathlib import Path, PureWindowsPath
from typing import TYPE_CHECKING, Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from fly_ruler_core._filesystem import _filesystem_path, _normalized_path
from fly_ruler_core.model.settings import ModelSettings
from fly_ruler_core.model.types import SO3Integrator

from .types import Artifact, ArtifactFile, ArtifactKind

if TYPE_CHECKING:
    from fly_ruler_core.model.program import ModelProgram

_SCHEMA_VERSION = 8
_LAYOUT_VERSION = 2
_MODEL_PROGRAM_VERSION = 5


class _SavedSettings(BaseModel):
    """落盘设置没有默认值；整数步长保留原 JSON 数值表示以维持模型身份。"""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    dt: int | float
    integrator: str
    so3_integrator: SO3Integrator


class _ModelSection(BaseModel):
    """模型自身的保存字段；目标和工程在同层追加的事实由各自的恢复入口解释。"""

    model_config = ConfigDict(strict=True, frozen=True, extra="ignore")
    model_program_version: int
    name: Annotated[str, Field(min_length=1)]
    plan_key: Annotated[str, Field(min_length=1)]
    program_key: Annotated[str, Field(min_length=1)]
    settings: _SavedSettings

    @classmethod
    def from_program(cls, program: ModelProgram) -> Self:
        """写出模型完整身份与确定设置，不把运行状态或领域默认值规则写入文件。"""
        return cls(
            model_program_version=_MODEL_PROGRAM_VERSION,
            name=program.name,
            plan_key=program.plan_key,
            program_key=program.program_key,
            settings=_SavedSettings.model_validate(
                program.settings, from_attributes=True
            ),
        )

    @classmethod
    def decode(cls, metadata: Mapping[str, object], path: Path) -> Self:
        """按模型字段投影解析，报告清单路径和具体字段，不要求执行契约有效。"""
        try:
            section = cls.model_validate(dict(metadata))
        except ValidationError as error:
            details = "; ".join(
                f"metadata.{'.'.join(map(str, issue['loc']))}: {issue['msg']}"
                for issue in error.errors(include_input=False, include_url=False)
            )
            raise ValueError(f"{path}: {details}") from error
        if section.model_program_version != _MODEL_PROGRAM_VERSION:
            raise ValueError(
                f"{path}: metadata.model_program_version requires "
                f"{_MODEL_PROGRAM_VERSION}, got {section.model_program_version}; "
                "regenerate this artifact"
            )
        return section

    def restore_settings(self, path: Path) -> ModelSettings:
        """由领域构造器检查步长和积分设置，不重新解释声明或替换字段。"""
        values = self.settings
        try:
            return ModelSettings(
                dt=values.dt,
                integrator=values.integrator,
                so3_integrator=values.so3_integrator,
            )
        except ValueError as error:
            raise ValueError(f"{path}: metadata.settings: {error}") from error


class _FileEntry(BaseModel):
    """清单和工程 inventory 共用的本地相对路径与内容身份。"""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    path: str
    size: Annotated[int, Field(ge=0)]
    checksum: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]

    @classmethod
    def from_file(cls, root: Path, path: Path) -> Self:
        """发布时采集目录内实际文件的大小和摘要。"""
        relative = _normalized_path(path).relative_to(_normalized_path(root))
        data = _filesystem_path(path).read_bytes()
        return cls(
            path=relative.as_posix(),
            size=len(data),
            checksum=hashlib.sha256(data).hexdigest(),
        )

    def resolve(self, root: Path) -> Path:
        """解析本地文件，不允许绝对路径、父目录跳转或符号链接越界。"""
        if (
            PureWindowsPath(self.path).anchor
            or ".." in PureWindowsPath(self.path).parts
        ):
            raise ValueError(
                f"Artifact file path must be relative to its directory: {self.path}"
            )
        target = _normalized_path(root / self.path)
        target.relative_to(root)
        return target

    def verify(self, path: Path) -> None:
        """仅当消费此文件时核对实际字节。"""
        data = _filesystem_path(path).read_bytes()
        if len(data) != self.size or hashlib.sha256(data).hexdigest() != self.checksum:
            raise ValueError(f"Artifact checksum mismatch: {path}")


class _ProjectInventory(BaseModel):
    """记录独立工程交付的所有文件，保留非角色文件的目录结构。"""

    model_config = ConfigDict(strict=True, extra="forbid")
    files: tuple[_FileEntry, ...]

    def verified_paths(
        self, root: Path, inventory: Path, verified: dict[Path, _FileEntry]
    ) -> tuple[Path, ...]:
        """核对库存内容、唯一性及全部声明角色的覆盖，返回可复制的相对路径。"""
        indexed: set[Path] = set()
        for entry in self.files:
            path = entry.resolve(root)
            if path in indexed or path in (root / "manifest.json", inventory):
                raise ValueError(f"Duplicate or reserved project file: {path}")
            if path not in verified:
                entry.verify(path)
            elif entry != verified[path]:
                raise ValueError(f"Project inventory disagrees with manifest: {path}")
            indexed.add(path)
        if not verified.keys() - {inventory} <= indexed:
            raise ValueError("Source project inventory omits declared artifact files")
        return tuple(sorted(path.relative_to(root) for path in indexed))


class _Manifest[Entry](BaseModel):
    """仅解释存储索引；模型与目标字段由对应阶段解码。"""

    model_config = ConfigDict(strict=True, extra="forbid")
    schema_version: int
    layout_version: int
    kind: ArtifactKind
    key: str
    metadata: dict[str, object]
    dependencies: dict[str, str]
    files: dict[ArtifactFile, Entry]

    @classmethod
    def read(cls, path: Path) -> Self:
        """从 JSON 验证字段并报告清单路径及不受支持的格式。"""
        try:
            raw = _filesystem_path(path).read_bytes()
        except FileNotFoundError as error:
            raise FileNotFoundError(
                f"FlyRuler artifact manifest not found: {path}"
            ) from error
        try:
            manifest = cls.model_validate_json(raw)
        except ValidationError as error:
            raise ValueError(
                "Invalid FlyRuler artifact schema/layout; recompile this model: "
                f"{path}: {error}"
            ) from error
        if (manifest.schema_version, manifest.layout_version) != (
            _SCHEMA_VERSION,
            _LAYOUT_VERSION,
        ):
            raise ValueError(
                "Unsupported FlyRuler artifact schema/layout; "
                f"recompile this model: {path}"
            )
        return manifest


@dataclass
class _Node:
    """闭包节点缓存本地已解释的角色记录；依赖边指向相邻清单。"""

    manifest: _Manifest[JsonValue]
    dependencies: dict[str, Path]
    records: dict[ArtifactFile, _FileEntry] = field(default_factory=dict)

    def record(self, path: Path, role: ArtifactFile) -> tuple[Path, _FileEntry]:
        """首次消费该角色时严格解释其记录，不检查其他角色的条目或内容。"""
        try:
            if role not in self.records:
                self.records[role] = _FileEntry.model_validate(
                    self.manifest.files[role]
                )
            entry = self.records[role]
            return entry.resolve(path.parent), entry
        except ValueError as error:
            raise ValueError(
                f"Invalid artifact file {role.value} in {path}: {error}"
            ) from error


class _ManifestIndex:
    """打开时固定根清单，首次查询文件时建立依赖先于使用者的角色索引。"""

    def __init__(self, path: Path) -> None:
        """接受产物目录或显式清单路径，不读取角色文件。"""
        self.path = _normalized_path(
            path if path.name == "manifest.json" else path / "manifest.json"
        )
        self.root = _Manifest[JsonValue].read(self.path)

    @cached_property
    def nodes(self) -> dict[Path, _Node]:
        """先解析依赖清单，按依赖顺序返回节点；不读取角色文件。"""
        nodes: dict[Path, _Node] = {}
        active: set[Path] = set()

        def visit(path: Path) -> _Node:
            """以规范清单路径去重；活动路径再次出现表示依赖环。"""
            if path in nodes:
                return nodes[path]
            if path in active:
                raise ValueError(f"Artifact dependency cycle detected: {path}")
            active.add(path)
            manifest = (
                self.root if path == self.path else _Manifest[JsonValue].read(path)
            )
            dependencies = {}
            for name, relative in manifest.dependencies.items():
                if PureWindowsPath(relative).anchor:
                    raise ValueError(
                        f"Artifact dependency must be relative: {relative}"
                    )
                dependency = _normalized_path(path.parent / relative)
                dependencies[name] = dependency
                visit(dependency)
            active.remove(path)
            nodes[path] = _Node(manifest, dependencies)
            return nodes[path]

        visit(self.path)
        return nodes

    def _roles(
        self, selected: ArtifactFile | None
    ) -> dict[Path, dict[ArtifactFile, tuple[Path, _FileEntry]]]:
        """按依赖顺序合并所请求的角色；完整恢复时 selected 为 None。"""
        closures: dict[Path, dict[ArtifactFile, tuple[Path, _FileEntry]]] = {}
        for path, node in self.nodes.items():
            files: dict[ArtifactFile, tuple[Path, _FileEntry]] = {}

            inherited = (
                item
                for dep in node.dependencies.values()
                for item in closures[dep].items()
            )
            local = (
                (role, node.record(path, role))
                for role in node.manifest.files
                if selected is None or role == selected
            )
            for role, record in chain(inherited, local):
                if files.setdefault(role, record) != record:
                    raise ValueError(
                        f"Duplicate artifact file role {role.value!r}: {path}"
                    )
            closures[path] = files
        return closures

    def lookup(self, role: ArtifactFile) -> tuple[Path, _FileEntry] | None:
        """仅定位所选角色，不读取文件内容。"""
        return self._roles(role)[self.path].get(role)

    def verify(self, *, cache_hit: bool = True) -> Artifact:
        """验证全部角色与工程库存，按相同索引恢复具名依赖关系。"""
        closures = self._roles(None)
        loaded: dict[Path, Artifact] = {}
        for path, node in self.nodes.items():
            records = closures[path]
            manifest = node.manifest
            for role in manifest.files:
                target, entry = records[role]
                try:
                    entry.verify(target)
                except FileNotFoundError as error:
                    raise ValueError(f"Artifact file is missing: {target}") from error
            files = {role: record[0] for role, record in records.items()}
            project_files: tuple[Path, ...] = ()
            if manifest.kind == "source-project":
                inventory = files.get(ArtifactFile.PROJECT_INVENTORY)
                if inventory is None:
                    raise ValueError(f"Source project has no file inventory: {path}")
                project_files = _ProjectInventory.model_validate_json(
                    _filesystem_path(inventory).read_bytes()
                ).verified_paths(path.parent, inventory, dict(records.values()))
            loaded[path] = Artifact(
                kind=manifest.kind,
                key=manifest.key,
                path=path.parent,
                cache_hit=cache_hit,
                files=files,
                _metadata=manifest.metadata,
                dependencies={name: loaded[p] for name, p in node.dependencies.items()},
                _project_files=project_files,
            )
        return loaded[self.path]
