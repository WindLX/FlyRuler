"""公开面判据：哪些模块与名字该出现在 API 参考里。

生成器用它决定页面集合，门禁用它决定检查范围，因此规则只写这一份。
core、std 和 ROS 2 仅收录由 `__all__` 声明的公开入口及所在命名空间。
"""

from __future__ import annotations

from pathlib import Path

from griffe import Alias, Module, Object

#: griffe 的成员既可能是对象本体，也可能是指向它的别名。
type Member = Object | Alias

_EXPLICIT_EXPORT_PACKAGES = frozenset(
    {"fly_ruler_core", "fly_ruler_std", "fly_ruler_ros2"}
)


def is_private(path: str) -> bool:
    """Return whether any segment of a dotted path is private."""
    return any(segment.startswith("_") for segment in path.split("."))


def collect_modules(module: Module, found: dict[str, Module]) -> None:
    """Index every module in the tree by dotted path."""
    found[module.path] = module
    for member in module.members.values():
        if isinstance(member, Module):
            collect_modules(member, found)


def _has_explicit_public_entry(module: Module) -> bool:
    """Check whether a module or namespace declares a public API."""
    if is_private(module.path):
        return False
    if module.exports is not None and module.exports:
        return True
    return module.is_init_module and any(
        _has_explicit_public_entry(member)
        for member in module.members.values()
        if isinstance(member, Module)
    )


#: 无显式导出声明时，griffe 的成员顺序取决于包目录的扫描顺序，会随文件系统
#: 与检出方式变化；统一排序，保证 `just api` 在任何机器上生成同样的页面。
def public_names(module: Module) -> list[str]:
    """Return the names a documented module exposes.

    Explicit export lists keep their declaration order; scans are sorted.
    """
    if module.exports is not None:
        return [
            name
            for name in module.exports
            if isinstance(name, str) and name in module.members
        ]
    if module.is_init_module:
        return sorted(
            name
            for name, member in module.members.items()
            if isinstance(member, Module)
            and not name.startswith("_")
            and (
                module.package.path not in _EXPLICIT_EXPORT_PACKAGES
                or _has_explicit_public_entry(member)
            )
        )
    if module.package.path in _EXPLICIT_EXPORT_PACKAGES:
        return []
    return sorted(
        name
        for name, member in module.members.items()
        if not name.startswith("_") and not isinstance(member, Alias)
    )


def documented_modules(root: Module, found: dict[str, Module]) -> dict[str, Module]:
    """Return public entries and their namespace pages, keyed by dotted path."""
    if root.path in _EXPLICIT_EXPORT_PACKAGES:
        return {
            path: module
            for path, module in found.items()
            if _has_explicit_public_entry(module)
        }
    return {
        path: module
        for path, module in found.items()
        if not is_private(path)
        and not (module.exports is not None and not module.exports)
    }


def page_path(module: Module) -> Path:
    """Return the page of a documented module relative to its package directory."""
    relative = module.path.partition(".")[2]
    if not relative:
        return Path("index.md")
    path = Path(*relative.split("."))
    if module.is_init_module:
        return path / "index.md"
    return path.with_suffix(".md")


def defining_module(module: Module, name: str, documented: dict[str, Module]) -> str:
    """Find the reference page that owns an export's detailed contract.

    Follow public re-exports only when the destination documents the same name.
    A private implementation or an external package leaves the contract on the
    last public page, rather than linking to a missing anchor.
    """
    owner = module
    member = module.members[name]
    if isinstance(member, Module):
        return member.path
    while isinstance(member, Alias):
        target = member.target
        if isinstance(target, Module):
            return target.path
        path = member.target_path.rpartition(".")[0]
        if path not in documented or name not in public_names(documented[path]):
            target = member.final_target
            path = target.module.path if target.module is not None else ""
        if path not in documented or name not in public_names(documented[path]):
            break
        owner = documented[path]
        member = owner.members[name]
    return owner.path


def resolved(member: Member) -> Member | None:
    """Return the object an alias points at, or the member itself."""
    if isinstance(member, Alias):
        try:
            return member.final_target
        except Exception:  # noqa: BLE001 - 未解析的别名按原样保留
            # pragma: no cover - unresolved aliases stay aliases
            return None
    return member
