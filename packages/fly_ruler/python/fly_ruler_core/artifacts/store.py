"""FlyRuler 各编译阶段的内部内容寻址存储。

编译器与 CasADi 第二阶段代码生成执行不同的计算，但持久化归属不能在两者
之间重复。本模块提供内容键、锁、文件与清单完整性和依赖加载；publication 统一控制缓存与
原子目录提交，阶段闭包分别是 plan、target-program 与 source-project。

每份 artifact 清单声明 current-schema 与 layout_version 2，另含 `kind`、`key`、
`metadata`、`dependencies` 与 `files`；按 kind 区分的配置放在
`metadata` 下。清单最后写入，因此它的存在意味着所有引用文件都已完整，
缓存读者不会看到只生成了一半的目录。

`_ArtifactStore` 属于基础设施而非公开 API；用户拿到的是已通过递归校验
和依赖验证的不可变 `Artifact`。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar, cast

from filelock import FileLock

from fly_ruler_core import _core
from fly_ruler_core._filesystem import filesystem_path, normalized_path, path_failure
from fly_ruler_core.artifacts import Artifact, ArtifactFile, ArtifactKind
from fly_ruler_core.artifacts.manifest import (
    LAYOUT_VERSION,
    SCHEMA_VERSION,
    read_manifest,
)
from fly_ruler_core.model.declaration import ModelDeclaration

PLAN_SCHEMA_VERSION = 9
"""编译计划 artifact 的 schema 版本。"""
ArrayT = TypeVar("ArrayT")
"""后端数组类型变量。"""


@dataclass(frozen=True)
class PlanArtifactLocation:
    """不依赖后端注册的系统与 Rust plan 内容位置。"""

    root: Path
    system_key: str
    plan_key: str
    system_dir: Path
    plan_dir: Path
    system_ir: dict[str, object]

    @property
    def lock_path(self) -> Path:
        return self.plan_dir.parent / f".{self.plan_key}.lock"


class _ArtifactStore:
    """在某个缓存根目录下校验并发布不可变 artifact。

    该实现刻意保持具体：编译编排与代码生成调用同一小组操作，而不是继承
    存储协议，也不在各目标模块里重复实现清单逻辑。
    """

    def __init__(self, root: str | Path) -> None:
        """创建绑定到缓存根目录的存储。

        Args:
            root: 缓存根目录。
        """
        self.root = normalized_path(root)
        """解析后的绝对缓存根目录。"""

    def locate(
        self,
        model_name: str,
        kind: ArtifactKind,
        key: str,
        *,
        upstream: Artifact | None = None,
    ) -> Path:
        """统一定位阶段目录；program 派生目标沿用来源模型分组。"""
        group = re.sub(r"[^a-zA-Z0-9_.-]+", "_", model_name).strip("_") or "model"
        if group in (".", ".."):
            group = "model"
        return self.root / f"v{LAYOUT_VERSION}" / group / kind / key

    @contextmanager
    def building(self, destination: Path) -> Generator[Path, None, None]:
        """Use the artifact publication transaction, retaining failed build logs."""
        from .publication import staged_output

        with staged_output(
            destination, overwrite=True, require_manifest=True, retain_failed=True
        ) as stage:
            yield stage

    def content_key(
        self, value: object, fingerprint_paths: tuple[Path, ...] = ()
    ) -> str:
        """先哈希规范配置，再哈希实现文件的精确内容。

        Args:
            value: 可 JSON 序列化的配置值。
            fingerprint_paths: 参与指纹的文件路径，默认空元组。

        Returns:
            十六进制 sha256 内容键。
        """
        encoded = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
        digest = hashlib.sha256(encoded)
        if fingerprint_paths:
            base = Path(
                os.path.commonpath(
                    tuple(str(path.parent) for path in fingerprint_paths)
                )
            )
            for path in sorted(
                fingerprint_paths, key=lambda path: path.relative_to(base).as_posix()
            ):
                digest.update(path.relative_to(base).as_posix().encode())
                digest.update(path.read_bytes())
        return digest.hexdigest()

    def closure_key(
        self, metadata: Mapping[str, object], files: Mapping[ArtifactFile, Path]
    ) -> str:
        """Hash declared content and the compiler's canonical semantic plan identity.

        The Rust CBOR encoder does not order maps. Its raw bytes remain checked by
        the file manifest, while the canonical declaration and compiler fingerprint
        identify that one role. All other roles include their actual content.
        """
        roles: dict[str, object] = {}
        for role, path in sorted(files.items()):
            if role is ArtifactFile.COMPILED_PLAN:
                key = metadata.get("plan_key")
                if not isinstance(key, str) or not key:
                    raise ValueError("A closed program requires a semantic plan_key")
                roles[role.value] = {"plan_key": key}
            else:
                roles[role.value] = {
                    "size": path.stat().st_size,
                    "checksum": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
        return self.content_key({"metadata": dict(metadata), "files": roles})

    def lock(self, path: Path) -> FileLock:
        """返回保护某个内容键的跨进程锁。

        Args:
            path: 锁文件路径。

        Returns:
            尚未获取的文件锁对象。
        """
        path = filesystem_path(path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            path_failure(error, stage="artifact_lock", destination=path)
            raise
        return FileLock(str(path))

    def write_bytes(self, path: Path, data: bytes) -> None:
        """原子替换文件，不暴露写了一半的缓存项。

        Args:
            path: 目标文件路径。
            data: 写入的字节内容。
        """
        path = filesystem_path(path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            staging = path.with_name(f".{path.name}.{os.getpid()}.tmp")
            staging.write_bytes(data)
            staging.replace(path)
        except OSError as error:
            path_failure(error, stage="write_artifact", destination=path)
            raise

    def write_json(self, path: Path, value: object) -> None:
        """把值以 UTF-8 JSON 原子写入文件。

        Args:
            path: 目标文件路径。
            value: 可 JSON 序列化的值。
        """
        self.write_bytes(
            path,
            json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True).encode(),
        )

    def system_schema(
        self, source: ModelDeclaration, *, include_exprs: bool
    ) -> dict[str, object]:
        """返回剥离载荷、且内容键稳定的 SystemIR 字典。

        Args:
            source: 待序列化的 SystemIR 构建器。
            include_exprs: 是否保留表达式定义。

        Returns:
            去除会话级 `expr_id` 后的 schema 字典。

        Note:
            `expr_id` 是 Rust 分配的编写会话标识，同一个 Python 模型两次
            构造时可能从 `e1` 变成 `e2`，但它不改变表达式含义或拓扑。
            若把它留在规范键里，所有带表达式的模型都无法命中热缓存；递归
            规范化在 Rust 导出边界处理载荷摘要和这个显式非语义字段，算子、
            参数、元数据、路径与载荷校验和仍属于键的一部分。
        """
        return cast(
            dict[str, object],
            source.ir._artifact_schema(include_exprs=include_exprs, canonical=True),
        )

    def publish(
        self,
        path: Path,
        *,
        kind: str,
        key: str,
        metadata: Mapping[str, object],
        dependencies: Mapping[str, Artifact],
        files: Mapping[ArtifactFile, Path],
    ) -> Artifact:
        """校验每个声明的文件都存在后发布 current-schema artifact 清单。

        Args:
            path: 本次发布的 artifact 目录。
            kind: artifact 种类。
            key: artifact 内容键。
            metadata: 写入清单的元数据。
            dependencies: 依赖名到 artifact 的映射。
            files: 文件角色到路径的映射。

        Returns:
            刚发布的 artifact。

        Raises:
            FileNotFoundError: 声明的文件不存在。
            ValueError: 文件不在发布目录内。
        """
        path = normalized_path(path)
        filesystem_path(path).mkdir(parents=True, exist_ok=True)
        file_entries: dict[str, dict[str, object]] = {}
        for role, file_path in files.items():
            resolved = normalized_path(file_path)
            if not filesystem_path(resolved).is_file():
                raise FileNotFoundError(
                    f"Cannot publish missing artifact file {role.value!r}: {resolved}"
                )
            try:
                relative = resolved.relative_to(path)
            except ValueError as error:
                raise ValueError(
                    f"Artifact file {resolved} must be inside {path}"
                ) from error
            data = filesystem_path(resolved).read_bytes()
            file_entries[role.value] = {
                "path": relative.as_posix(),
                "size": len(data),
                "checksum": hashlib.sha256(data).hexdigest(),
            }

        manifest = {
            "schema_version": SCHEMA_VERSION,
            "layout_version": LAYOUT_VERSION,
            "kind": kind,
            "key": key,
            "metadata": dict(metadata),
            "dependencies": {
                name: os.path.relpath(artifact.manifest_path, path)
                for name, artifact in dependencies.items()
            },
            "files": file_entries,
        }
        self.write_json(path / "manifest.json", manifest)
        return self.open(path, expected_kind=kind, cache_hit=False)

    def open(
        self,
        path: str | Path,
        *,
        expected_kind: str | None = None,
        cache_hit: bool = True,
    ) -> Artifact:
        """递归加载并校验完整的 current-schema artifact 依赖图。

        Args:
            path: artifact 目录或清单路径。
            expected_kind: 期望的 artifact 种类，默认 None 表示不校验。
            cache_hit: 标记该 artifact 是否来自缓存命中，默认 True。

        Returns:
            校验通过的 artifact。

        Raises:
            ValueError: schema 不受支持、清单格式错误、出现依赖环、文件角色
                重复或校验和不匹配。
            FileNotFoundError: 清单文件不存在。
        """
        resolved = normalized_path(path)
        manifest_path = (
            resolved if resolved.name == "manifest.json" else resolved / "manifest.json"
        )
        loaded: dict[Path, Artifact] = {}
        active: list[Path] = []

        def load_manifest(current: Path) -> Artifact:
            current = normalized_path(current)
            if current in loaded:
                return loaded[current]
            if current in active:
                cycle = " -> ".join(path.as_posix() for path in (*active, current))
                raise ValueError(f"Artifact dependency cycle detected: {cycle}")
            if not filesystem_path(current).is_file():
                raise FileNotFoundError(
                    f"FlyRuler artifact manifest not found: {current}"
                )

            raw = read_manifest(current)
            kind = cast(ArtifactKind, raw["kind"])
            key = cast(str, raw["key"])
            metadata = cast(dict[str, object], raw["metadata"])
            dependency_entries = cast(dict[str, object], raw["dependencies"])
            file_entries = cast(dict[str, object], raw["files"])

            active.append(current)
            dependencies: dict[str, Artifact] = {}
            for name, relative in dependency_entries.items():
                if not isinstance(name, str) or not isinstance(relative, str):
                    raise ValueError(f"Invalid artifact dependency in {current}")
                dependencies[name] = load_manifest(
                    normalized_path(current.parent / relative)
                )
            active.pop()

            # 依赖文件经由子 artifact 对外暴露。共享图节点可能由
            # 多条边到达；角色与路径都相同的重复项无害，而两个不同文件
            # 声明同一个带类型的角色会让公开查找产生歧义，
            # 因此被拒绝。
            files: dict[ArtifactFile, Path] = {}
            for dependency in dependencies.values():
                for role, dependency_file in dependency.files.items():
                    existing = files.get(role)
                    if existing is not None and existing != dependency_file:
                        raise ValueError(
                            f"Duplicate artifact file role {role.value!r}: "
                            f"{existing} and {dependency_file}"
                        )
                    files[role] = dependency_file

            for raw_role, raw_entry in file_entries.items():
                if not isinstance(raw_role, str) or not isinstance(raw_entry, dict):
                    raise ValueError(f"Invalid artifact file entry in {current}")
                try:
                    role = ArtifactFile(raw_role)
                except ValueError as error:
                    raise ValueError(
                        f"Unknown artifact file role {raw_role!r}: {current}"
                    ) from error
                relative = raw_entry.get("path")
                size = raw_entry.get("size")
                checksum = raw_entry.get("checksum")
                if (
                    not isinstance(relative, str)
                    or not isinstance(size, int)
                    or not isinstance(checksum, str)
                ):
                    raise ValueError(
                        f"Incomplete artifact file entry {raw_role!r}: {current}"
                    )
                target = normalized_path(current.parent / relative)
                if not filesystem_path(target).is_file():
                    raise ValueError(f"Artifact file is missing: {target}")
                data = filesystem_path(target).read_bytes()
                if len(data) != size or hashlib.sha256(data).hexdigest() != checksum:
                    raise ValueError(f"Artifact checksum mismatch: {target}")
                existing = files.get(role)
                if existing is not None and existing != target:
                    raise ValueError(
                        f"Duplicate artifact file role {role.value!r}: "
                        f"{existing} and {target}"
                    )
                files[role] = target

            if kind == "source-project":
                inventory_path = files.get(ArtifactFile.PROJECT_INVENTORY)
                if inventory_path is None:
                    raise ValueError(f"Source project has no file inventory: {current}")
                inventory: object = json.loads(
                    inventory_path.read_text(encoding="utf-8")
                )
                if not isinstance(inventory, dict) or not isinstance(
                    inventory.get("files"), list
                ):
                    raise ValueError(
                        f"Invalid source project inventory: {inventory_path}"
                    )
                for record in inventory["files"]:
                    if not isinstance(record, dict) or not isinstance(
                        record.get("path"), str
                    ):
                        raise ValueError(
                            f"Invalid project file record: {inventory_path}"
                        )
                    project_file = normalized_path(current.parent / record["path"])
                    project_file.relative_to(current.parent)
                    data = project_file.read_bytes()
                    if len(data) != record.get("size") or hashlib.sha256(
                        data
                    ).hexdigest() != record.get("checksum"):
                        raise ValueError(
                            f"Project file checksum mismatch: {project_file}"
                        )

            artifact = Artifact(
                kind=kind,
                key=key,
                path=current.parent,
                cache_hit=cache_hit,
                files=files,
                dependencies=dependencies,
                metadata=metadata,
            )
            loaded[current] = artifact
            return artifact

        artifact = load_manifest(manifest_path)
        if expected_kind is not None and artifact.kind != expected_kind:
            raise ValueError(
                f"Expected FlyRuler {expected_kind} artifact, got "
                f"{artifact.kind}: {manifest_path}"
            )
        return artifact

    def locate_plan(self, source: ModelDeclaration) -> PlanArtifactLocation:
        """规范化一次声明，定位与注册表无关的系统及计划。"""
        canonical_ir = self.system_schema(source, include_exprs=True)
        system_key = self.content_key(
            {"schema": SCHEMA_VERSION, "system_ir": canonical_ir}
        )

        plan_key = self.plan_key(system_key)

        system_dir = self.locate(source.name, "system", system_key)
        return PlanArtifactLocation(
            self.root,
            system_key,
            plan_key,
            system_dir,
            self.locate(source.name, "plan", plan_key),
            canonical_ir,
        )

    def plan_key(self, system_key: str) -> str:
        """Semantic plan identity, independent of unordered CBOR map serialization."""
        extension = Path(_core.__file__)
        compiler_digest = hashlib.sha256(extension.read_bytes())
        compiler_digest.update(f"plan-schema:{PLAN_SCHEMA_VERSION}".encode())
        compiler_fingerprint = compiler_digest.hexdigest()
        return self.content_key(
            {
                "schema": PLAN_SCHEMA_VERSION,
                "system": system_key,
                "compiler": compiler_fingerprint,
            }
        )


__all__: list[str] = []
