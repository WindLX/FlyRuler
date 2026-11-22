"""FlyRuler 各编译阶段的内部内容寻址存储。

编译器与 CasADi 第二阶段代码生成执行不同的计算，但持久化归属不能在两者
之间重复。本模块提供内容键、锁、文件与清单完整性和依赖加载；publication 提供暂存与
原子目录提交。compiler/projects 决定阶段身份、缓存策略及生成顺序。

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
from pathlib import Path

from filelock import FileLock

from fly_ruler_core._filesystem import _filesystem_path, _normalized_path, _path_failure

from .manifest import (
    _LAYOUT_VERSION,
    _SCHEMA_VERSION,
    _FileEntry,
    _Manifest,
    _ManifestIndex,
)
from .types import Artifact, ArtifactFile, ArtifactKind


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
        self.root = _normalized_path(root)
        """解析后的绝对缓存根目录。"""

    def locate(
        self,
        model_name: str,
        kind: ArtifactKind,
        key: str,
    ) -> Path:
        """按调用方提供的模型名、阶段和内容键定位目录，不决定阶段身份。"""
        group = re.sub(r"[^a-zA-Z0-9_.-]+", "_", model_name).strip("_") or "model"
        if group in (".", ".."):
            group = "model"
        return self.root / f"v{_LAYOUT_VERSION}" / group / kind / key

    @contextmanager
    def building(self, destination: Path) -> Generator[Path, None, None]:
        """开启产物发布事务；失败时保留构建日志，不覆盖已发布闭包。"""
        from ._publication import _staged_output

        with _staged_output(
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

    def lock(self, path: Path) -> FileLock:
        """返回保护某个内容键的跨进程锁。

        Args:
            path: 锁文件路径。

        Returns:
            尚未获取的文件锁对象。
        """
        path = _filesystem_path(path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            _path_failure(error, stage="artifact_lock", destination=path)
            raise
        return FileLock(str(path))

    def write_bytes(self, path: Path, data: bytes) -> None:
        """原子替换文件，不暴露写了一半的缓存项。

        Args:
            path: 目标文件路径。
            data: 写入的字节内容。
        """
        path = _filesystem_path(path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            staging = path.with_name(f".{path.name}.{os.getpid()}.tmp")
            staging.write_bytes(data)
            staging.replace(path)
        except OSError as error:
            _path_failure(error, stage="write_artifact", destination=path)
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

    def publish(
        self,
        path: Path,
        *,
        kind: ArtifactKind,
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
        path = _normalized_path(path)
        _filesystem_path(path).mkdir(parents=True, exist_ok=True)
        file_entries: dict[ArtifactFile, _FileEntry] = {}
        for role, file_path in files.items():
            resolved = _normalized_path(file_path)
            if not _filesystem_path(resolved).is_file():
                raise FileNotFoundError(
                    f"Cannot publish missing artifact file {role.value!r}: {resolved}"
                )
            file_entries[role] = _FileEntry.from_file(path, resolved)

        manifest = _Manifest[_FileEntry](
            schema_version=_SCHEMA_VERSION,
            layout_version=_LAYOUT_VERSION,
            kind=kind,
            key=key,
            metadata=dict(metadata),
            files=file_entries,
            dependencies={
                name: os.path.relpath(artifact.manifest_path, path)
                for name, artifact in dependencies.items()
            },
        )
        self.write_json(path / "manifest.json", manifest.model_dump(mode="json"))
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
        index = _ManifestIndex(Path(path))
        if expected_kind is not None and index.root.kind != expected_kind:
            raise ValueError(
                f"Expected FlyRuler {expected_kind} artifact, "
                f"got {index.root.kind}: {index.path}"
            )
        return index.verify(cache_hit=cache_hit)
