"""声明到完整模型程序的准备流程；不生成目标、不绑定执行。"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from fly_ruler_core.model.declaration import ModelDeclaration
    from fly_ruler_core.model.program import ModelProgram
    from fly_ruler_core.model.settings import ModelSettings
    from fly_ruler_core.operation import OperationContext


def prepare(
    definition: ModelDeclaration,
    *,
    settings: ModelSettings | None = None,
    context: OperationContext | None = None,
) -> ModelProgram:
    """将封口声明准备为数值语义与资源完整的模型程序。

    Args:
        definition: System.build 返回的独立声明。
        settings: 数值设置；省略使用默认值，积分方法在此解析为规范名称。
        context: 本次准备的缓存与存储策略。

    Returns:
        拥有计划、规范布局、资源数学结果和完整身份的 ModelProgram。

    Raises:
        TypeError: 声明或设置的类型不受支持。
        ValueError: 模型检查、积分方法或资源准备失败。
        FileNotFoundError: 只读准备缓存未命中。
    """

    from fly_ruler_core._core import PyCompiledPlan
    from fly_ruler_core.artifacts._assets import _read_assets, _write_assets
    from fly_ruler_core.artifacts._publication import _staged_output
    from fly_ruler_core.artifacts.store import _ArtifactStore
    from fly_ruler_core.artifacts.types import Artifact, ArtifactFile
    from fly_ruler_core.integrator._catalog import _available_methods, _get_tableau
    from fly_ruler_core.model._identity import _program_key
    from fly_ruler_core.model.assets import SourceAssets
    from fly_ruler_core.model.declaration import ModelDeclaration
    from fly_ruler_core.model.description import ModelDescription
    from fly_ruler_core.model.program import ModelProgram
    from fly_ruler_core.model.resources import PreparedResources
    from fly_ruler_core.model.settings import ModelSettings
    from fly_ruler_core.operation import OperationContext

    from ._plan import _compile_plan
    from ._resources import _RESOURCE_PREPARATION_VERSION, _prepare_resources

    if not isinstance(definition, ModelDeclaration):
        raise TypeError("prepare requires a ModelDeclaration returned by System.build")
    settings = ModelSettings() if settings is None else settings
    context = OperationContext() if context is None else context
    if not isinstance(settings, ModelSettings):
        raise TypeError("settings must be ModelSettings")
    tableau = _get_tableau(settings.integrator)
    if tableau is None:
        raise ValueError(
            f"Unknown integrator: {settings.integrator!r}. "
            f"Available: {', '.join(_available_methods())}"
        )
    settings = replace(settings, dt=float(settings.dt), integrator=tableau.id)
    preparation_version = _RESOURCE_PREPARATION_VERSION
    with TemporaryDirectory(prefix="flyruler-prepare-") as temporary:
        store = _ArtifactStore(context.store or Path(temporary))
        from fly_ruler_core.compiler._identity import _plan_identity

        plan_key, system_ir = _plan_identity(store, definition)
        cache_key = store.content_key(
            {"plan": plan_key, "resources": _RESOURCE_PREPARATION_VERSION}
        )
        destination = store.locate(definition.name, "plan", cache_key)

        def _cached() -> Artifact | None:
            """按本次准备策略读取完整缓存；刷新不复用、只读缺失失败，损坏条目不静默修补。"""
            if context.cache == "refresh":
                return None
            try:
                return store.open(destination, expected_kind="plan")
            except FileNotFoundError as error:
                if context.cache == "readonly":
                    raise FileNotFoundError(
                        f"FlyRuler readonly preparation cache miss: {destination}"
                    ) from error
                return None
            except ValueError:
                if context.cache == "readonly":
                    raise
                return None

        artifact = _cached()
        if artifact is None:
            with store.lock(destination.parent / f".{cache_key}.lock"):
                artifact = _cached()
                if artifact is None:
                    plan = _compile_plan(definition)
                    resources, assets = _prepare_resources(plan, definition.assets)
                    with _staged_output(destination, overwrite=True) as stage:
                        files = {
                            ArtifactFile.COMPILED_PLAN: stage / "compiled_plan.bin.zst",
                            ArtifactFile.SYSTEM_IR: stage / "system_ir.json",
                            ArtifactFile.PREPARED_RESOURCES: stage
                            / "prepared_resources.json",
                        }
                        store.write_bytes(
                            files[ArtifactFile.COMPILED_PLAN],
                            bytes(plan.to_artifact_bytes()),
                        )
                        store.write_json(files[ArtifactFile.SYSTEM_IR], system_ir)
                        store.write_json(
                            files[ArtifactFile.PREPARED_RESOURCES], resources.to_dict()
                        )
                        if assets:
                            files[ArtifactFile.ASSETS] = stage / "assets.npz"
                            _write_assets(files[ArtifactFile.ASSETS], assets)
                        store.publish(
                            stage,
                            kind="plan",
                            key=cache_key,
                            metadata={
                                "name": definition.name,
                                "resource_preparation_version": preparation_version,
                            },
                            files=files,
                            dependencies={},
                        )
                    artifact = store.open(destination, expected_kind="plan")
        plan_bytes = artifact.file(ArtifactFile.COMPILED_PLAN).read_bytes()
        plan = PyCompiledPlan.from_artifact_bytes(plan_bytes)
        resources = PreparedResources(
            cast(
                dict[str, dict[str, object]],
                json.loads(artifact.file(ArtifactFile.PREPARED_RESOURCES).read_text()),
            )
        )
        assets = (
            SourceAssets(_read_assets(artifact.file(ArtifactFile.ASSETS)))
            if ArtifactFile.ASSETS in artifact.files
            else SourceAssets({})
        )
        description = ModelDescription.from_plan(plan, name=definition.name)
        return ModelProgram(
            plan,
            settings,
            system_ir,
            plan_bytes,
            plan_key,
            description,
            assets,
            resources,
            _program_key(plan_key, settings, description, resources),
        )
