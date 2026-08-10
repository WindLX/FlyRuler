# 编译产物与缓存

FlyRuler 将 Rust 编译计划、backend 源码、大数组 assets、向量布局以及 CasADi/native 构建结果统一放在项目的 `build/flyruler`。该目录类似 CMake 的 build tree 或 Cargo 的 target tree：可以检查、复用，也可以整体删除后重新生成。

## 配置

```python
from pathlib import Path

import fly_ruler_core as fr

model = fr.Compiler(
    fr.CompilerSpec(
        backend=fr.backends.casadi,
        integrator="rk4",
        dt=0.01,
        artifact_dir=Path("build/flyruler"),
        cache_policy="reuse",
        verbosity="summary",
    )
).compile(builder)
```

`reuse` 命中有效 artifact 时恢复，缺失时编译；`rebuild` 强制重新执行；`readonly` 在缺失时失败；`off` 不读写磁盘。产物不使用 latest 指针，`Compiler.load_artifact()` 只从确切 backend artifact 恢复：

```python
restored = fr.Compiler.load_artifact(model.artifact.path)
```

verbosity 只控制当前调用的终端渲染，不参与 artifact key。`summary` 可以直接确认 backend/native/project 是否命中缓存，`detailed` 可以区分 plan hit、backend lowering、CasADi C generation 和 artifact publish；结构化事件见[编译器](/dev/core/compiler)。

## 分层目录

每个模型内容键下包含轻量 `system_ir.json`、外置 `assets.npz`、压缩 `compiled_plan.bin.zst`、可读 `plan_summary.json` 和 backend 源码/layout。目录结构为 `<artifact-root>/<model>/<system-key>/system|plans|backends|native`。CasADi backend 还保存 `continuous.casadi`、`discrete.casadi` 和 `constrain.casadi`；native codegen 在同一 system artifact 下保留 `combined.c/.h`、wrapper、CMake build tree、共享库、构建日志和 manifest。

manifest schema v2 固定包含 `schema_version`、`kind`、`key`、`metadata`、`dependencies` 和 `files`。`files` 记录当前阶段拥有文件的相对路径、大小和 SHA-256，`dependencies` 记录前一阶段 manifest 的相对引用，backend → plan → system、native/project → backend。kind-specific 配置只放在 `metadata`，不存在 `system_key/plan_key/backend_key` 或另一套 `source/plan/assets` 顶层字段。

公开 `Artifact` 是 ArtifactStore 完成递归依赖、checksum、循环与重复 file role 校验后的不可变描述，不负责生成或修复产物：

```python
artifact = model.artifact
source = artifact.file(fr.ArtifactFile.BACKEND_SOURCE)
topology = artifact.file(fr.ArtifactFile.SYSTEM_IR)
system = artifact.dependency("system")
print(artifact.kind, artifact.key, artifact.path, artifact.cache_hit)
print(artifact.metadata)
```

`artifact.files` 是当前节点及全部依赖文件的只读 `ArtifactFile -> Path` 并集；不同文件声明同一 role 会被视为损坏。`artifact.dependencies` 保留具名直接依赖，`dependency(kind)` 可在完整依赖图中查询唯一 kind。native artifact 通过 `codegen(casadi_model, NativeCodegenSpec(cache_policy="readonly"))` 恢复，不提供独立 loader。ArtifactStore 与 payload registry 都是 core 内部基础设施，不从顶层导出。

System JSON 面向 Graph，只描述拓扑与 metadata，不包含完整 expression tree；可恢复表达式保存在压缩 plan 和生成源码中。大 resource 与 parameter default 在声明期由内部 PayloadRegistry 外置为 compact ref，checksum 参与 system key；只有 system manifest 缺失时才 collect 并压缩为 `assets.npz`，新 backend 或 warm compile 不会重复打包。

## Native、C++ 与 PX4

```python
from fly_ruler_core.codegen import CppProjectCodegenSpec, NativeCodegenSpec, codegen

native = codegen(casadi_model, NativeCodegenSpec(verbosity="detailed"))
cpp = codegen(
    casadi_model,
    CppProjectCodegenSpec(
        output_dir=Path("generated/controller"),
        verbosity="summary",
    ),
)
```

`fly-ruler-core[casadi]` 同时安装 CasADi 和 pybind11。二次 codegen 继承输入模型的 artifact root，不接受第二个 artifact directory。纯内存模型只能配合 `NativeCodegenSpec(cache_policy="off")` 临时构建，C++/PX4 工程要求持久 CasADi artifact。native key 包含模型 backend key、CasADi/pybind11/Python ABI、平台、CMake 与 C++ compiler 指纹、构建配置和 Jinja2 模板内容，因此缓存查询发生在 CasADi C generation 之前。

native 的 `configure.log`、`build.log`、生成 C、wrapper 和共享库都是 manifest 管理的 typed files。`verbosity="debug"` 只把同一条 CMake 输出流同步显示到终端，不创建另一份日志；失败目录没有 manifest，因而不会被误识别为完整 artifact。

## 可移植性与清理

`compiled_plan.bin.zst` 是严格绑定 FlyRuler schema 的内部缓存，不是跨版本交换格式。模型源码、资源原始数据和导出的 C++ project 才是长期保存内容。JAX artifact 缓存 FlyRuler 生成源码，不替代 JAX 自身的 XLA persistent cache。

删除 `build/flyruler` 不影响模型源码。manifest 不存在时，`reuse` 会构建，`readonly` 会报告 cache miss；已有 manifest 的依赖缺失、checksum 损坏或 schema 不匹配会明确报错，用户可使用 `cache_policy="rebuild"` 重建，编译器不会静默使用不可信产物。
