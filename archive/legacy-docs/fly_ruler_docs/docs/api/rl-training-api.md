# RL 训练基础设施 API

本页覆盖 `fly_ruler_rl.experiment`、`logging`、`training` 和 `checkpoint`。这些类型只管理本地训练基础设施，不解析任务配置，也不隐藏算法循环。

## 根包导出

```python
from fly_ruler_rl import (
    CheckpointKind,
    CheckpointManager,
    CheckpointRecord,
    Experiment,
    ExperimentRun,
    JsonValue,
    MetricScalar,
    MetricsLogger,
    RestoredSnapshot,
    RunManifest,
    RunPaths,
    RunStatus,
    TrainingProgress,
    TrainingSchedule,
    TrainingSession,
)
```

## `Experiment`

```python
Experiment(
    name: str,
    config_path: Path,
    output_root: Path,
    git_root: Path | None = None,
)
```

- `name` 只能包含字母、数字、`-`、`_`，且首字符必须是字母或数字。
- `config_path` 必须存在；内容不解析，只复制并计算 SHA-256。
- `output_root` 是所有实验名目录的父目录。
- `git_root` 可选；缺省从配置所在目录查询 Git commit、branch 和 dirty。查询失败时相应 manifest 字段为 `null`，不会伪造值。

### `create_run(seed, tag) -> ExperimentRun`

seed 必须非负。tag 会 trim 并把空格替换为 `_`，随后使用同一安全字符规则校验。run 名包含微秒 UTC timestamp，因此连续同 tag/seed 创建不会冲突，也不会复用旧目录。

创建操作原子复制配置并创建 `logs/checkpoints/artifacts/videos`；目录已存在时直接失败。

### `open_run(root) -> ExperimentRun`

只允许打开 `output_root/name/runs/` 的后代目录，防止调用方把其它路径误作为本实验 run。manifest schema 不合法时明确抛 `ValueError`。

## `RunPaths`

frozen dataclass 字段为 `root/config/manifest/logs/checkpoints/artifacts/videos`。训练脚本应只通过这些路径写入，不手工拼 run 结构。

## `RunStatus`

Enum 值：

| 值          | 含义                                   |
| ----------- | -------------------------------------- |
| `CREATED`   | 目录和 manifest 已创建，工作尚未开始   |
| `RUNNING`   | run 已进入执行阶段                     |
| `COMPLETED` | 正常终态                               |
| `FAILED`    | 普通异常终态                           |
| `ABORTED`   | `KeyboardInterrupt` 或明确用户中止终态 |

终态不可重新 start/complete/fail/abort。若要继续训练，应创建新 run，并在 summary 中记录 source snapshot。

## `RunManifest`

manifest JSON schema 对应字段：

- `schema_version`
- `experiment/tag/seed/status`
- `created_at/updated_at`
- `source_config`：run 内相对路径 `config.toml`
- `config_sha256`
- `git.commit/git.branch/git.dirty`
- `python/platform`
- `packages`：FlyRuler、JAX、Flax、Optax 等版本
- `summary: dict[str,JsonValue]`
- `artifacts: list[ArtifactRecord]`

`JsonValue` 只允许 JSON scalar、递归 list 或 string-key dict。manifest 使用临时文件和原子 replace，不会直接覆盖半写文件。

`RunManifest.to_json()` 返回符合上述 schema 的纯 `dict[str,JsonValue]`，供内部原子 writer 使用；调用方通常读取 dataclass 字段，不应另建第二套 manifest writer。

## `ExperimentRun`

`ExperimentRun.open(root)` 是不经过 `Experiment` ownership 检查的低层 classmethod，只校验 run 所需文件和 manifest schema。已知 experiment identity 时优先用 `Experiment.open_run()`。

### 生命周期方法

- `start()`：只允许 CREATED → RUNNING。
- `complete(summary=None)`：CREATED/RUNNING → COMPLETED，并合并 summary。
- `fail(message)`：CREATED/RUNNING → FAILED，写 `summary.error`。
- `abort(message)`：CREATED/RUNNING → ABORTED，写 `summary.abort_reason`。
- `update_summary(values)`：合并 JSON values 并立即原子落盘。

### Context manager

```python
with experiment.create_run(seed=0, tag="evaluation") as run:
    evaluate()
```

进入时调用 `start()`。无异常退出时，如果仍是 RUNNING，则 complete；`KeyboardInterrupt` 写 aborted；其它 `BaseException` 写 failed。context manager 返回 false，不吞异常。

### `register_artifact()`

```python
run.register_artifact(
    "evaluation",
    run.paths.artifacts / "evaluation.json",
    metadata={"episodes": 256, "seed": 10000},
)
```

artifact name 使用安全字符规则；文件必须位于 run root 内。manifest 保存相对路径、创建时间与 metadata。API 不要求文件位于 `artifacts/`，因此 weights 和 videos 也可登记，但禁止 run 外部路径。

## `MetricsLogger`

```python
MetricsLogger(logs_dir: Path, use_tensorboard: bool = True)
```

创建以下路径：

- `metrics.jsonl`：append-only 事实源。
- `metrics.csv`：`export_csv()` 或 `close()` 时派生。
- `tensorboard/`：开启时写 event。

### `log()`

```python
logger.log(
    step,
    metrics,
    environment_steps=environment_steps,
    stage="ppo",
    update_seconds=update_seconds,
    elapsed_seconds=elapsed_seconds,
)
```

metric value 允许 `int/float/bool/scalar jax.Array/scalar np.ndarray`。shape 不是 `()` 的 array 抛 `ValueError`。step 和 environment steps 必须非负；step 必须大于 JSONL 最后一行。固定字段与用户 metric 合并写一行 JSON。

`last_step` 返回恢复时读取到或最后写入的 step。`export_csv()` 每次读取整个 JSONL 并收集出现过的列；JSONL 中出现非 scalar 数据会失败。`close()` 导出 CSV、flush/close TensorBoard。logger 也是 context manager。

## `TrainingProgress`

```python
TrainingProgress(update: int, environment_steps: int, elapsed_seconds: float)
```

这是 `NamedTuple`，可直接放入 Orbax runtime PyTree。`environment_steps` 是调用方定义的样本计数，通常每次增加 `num_envs * horizon`。

## `TrainingSchedule`

```python
TrainingSchedule(
    total_updates,
    log_every=1,
    checkpoint_every=1,
)
```

interval 必须为正，total 可为 0。`should_log(update)` 与 `should_checkpoint(update)` 是无副作用判断；update 在区间外返回 false，interval 整除点和最终 update 返回 true。evaluation cadence 属于任务训练阶段设计，不进入通用 schedule。

## `TrainingSession`

```python
TrainingSession(
    logs_dir,
    schedule,
    progress=None,
    use_tensorboard=True,
)
```

session 只持有 metrics writer、schedule 和 progress，不持有 `ExperimentRun`。恢复进度不得超过 total updates；若已有 JSONL 的最后 step 超过恢复 progress，则拒绝继续，防止日志与 snapshot 分叉。run 的状态和 summary 由外层 `with run:` 明确管理。

### 方法

- `elapsed_seconds()`：当前累计 wall time。
- `record_update(update, environment_steps, stage, update_seconds, metrics)`：要求 update 连续，增加环境步，并在 schedule due 时写 metrics。
- `close()`：关闭 metrics writer 并从 JSONL 派生 CSV；重复调用安全。

session context 只负责关闭 logger，不改变 run 状态，也不吞异常。训练脚本保留 `range(progress.update + 1,total_updates + 1)`，因此循环边界在调用点可见。

## `CheckpointKind`

Enum 值为 `WEIGHTS` 和 `SNAPSHOT`。调用 `latest()` 时必须指定，不能用模糊字符串。

## `CheckpointRecord`

frozen dataclass 字段：

| 字段               | 含义                                   |
| ------------------ | -------------------------------------- |
| `name`             | actor/critic/training 等逻辑名         |
| `step`             | checkpoint step                        |
| `kind`             | weights 或 snapshot                    |
| `path`             | 相对 checkpoint root 的路径            |
| `created_at`       | UTC ISO timestamp                      |
| `schema_version`   | 当前为 1                               |
| `config_sha256`    | 创建 manager 时绑定的配置哈希          |
| `structure_sha256` | NNX/runtime TreeDef + shape/dtype 签名 |

index 使用 `checkpoint_index.json` 原子写入。

## `CheckpointManager`

```python
manager = CheckpointManager(run.paths.checkpoints, config_sha256=run.config_sha256)
```

config SHA 必须是 64 位小写十六进制。Orbax 只在首次保存或恢复 snapshot 时惰性创建；只处理 weights 不会启动 Orbax。manager context/`close()` 会等待 Orbax 工作并关闭资源，重复关闭安全。

### `save_weights(name, step, model) -> Path`

对 NNX module 执行 `nnx.split()`，把 `Param` 和 `BatchStat` flatten 为 safetensors key，并写 schema/config/structure metadata。已有同名同 step weights 时拒绝覆盖。

### `load_weights(path, model) -> ModuleT`

传入结构 template module，返回新的 merged module。loader 严格比较 tensor key、shape 和 dtype；适合新旧 safetensors weights，不依赖 index record。

### `save_snapshot(name, step, train_state, runtime_state) -> Path`

对 train state 执行 `nnx.split()`，只保存纯 NNX state；runtime 接受任意固定 JAX PyTree，如 environment state、GRU hidden、PRNG、progress 和额外任务 carry。TreeDef、shape、dtype 进入 structure SHA。

### `restore_snapshot(path, train_state_template, runtime_state_template)`

返回 `RestoredSnapshot[TrainStateT,RuntimeStateT]`，其中字段为 `train_state` 与 `runtime_state`。严格检查：

1. path 必须登记在当前 index。
2. kind 必须为 snapshot。
3. schema version 必须支持。
4. record config SHA 必须与 manager 一致。
5. 两个 template 的 TreeDef、shape、dtype 必须与保存时一致。

NNX template 的 `GraphDef` 用于 `nnx.merge()`，因此更换网络层数、hidden size、optimizer transform 或 runtime NamedTuple 字段都会失败，而不是部分恢复。

### Snapshot 编码与恢复不变量

保存时先执行 `graphdef,state = nnx.split(train_state)`，但只把 `nnx.to_pure_dict(state)` 交给 Orbax；Python module/optimizer 图不序列化。NNX state 与 runtime PyTree 分别按 JAX leaf 顺序编码为固定宽度编号 `00000000,00000001,...`，index 中的 structure SHA 同时覆盖两个 TreeDef 以及每个 leaf 的 shape/dtype。

Orbax 不为零元素 array 创建存储项，因此编码会跳过这类 leaf，但编号仍按原 TreeDef 位置推进。恢复时必须提供同结构 template：非空 leaf 从 Orbax 读取，零元素 leaf 从已通过 structure SHA 校验的 template 原样补回，然后分别执行 `jax.tree.unflatten()`。最后用 template 的 `GraphDef` 和恢复后的纯 NNX state 执行 `nnx.merge()`。这一设计避免把 NNX 的内部 path 表示当作稳定磁盘协议，同时保证 optimizer moments、environment state、GRU hidden、PRNG 和进度计数在同一 update 边界恢复。

schema 1 的结构哈希包含 `repr(PyTreeDef)`，这是现有 snapshot 的兼容约束。若未来更换为其它 canonical tree 表示，必须提升 schema version，不能让旧记录静默失效。

### `latest(name, kind)`

返回同 name/kind 最大 step 的 `CheckpointRecord`，不存在时返回 `None`。record.path 相对 `manager.root_dir`，不是 run root。

## 完整示例

以下 snippet 由文档 pre-commit 在 CPU 上实际执行：

<<< ../snippets/rl_training_infrastructure.py

## 推荐恢复流程

1. 从同一 TOML 创建新 run，保证配置 SHA 与 snapshot 一致。
2. 用当前代码构造 model/train state/runtime template。
3. 在 source checkpoint directory 创建 manager 并 restore。
4. 用恢复的 `TrainingProgress` 创建新 run 的 `TrainingSession`。
5. 从 `range(restored_progress.update + 1,schedule.total_updates + 1)` 继续，保存到新 run，不覆盖 source run。
6. 在新 manifest 记录 `resumed_from` source path。

正式训练应保存完整 snapshot；weights 只用于评估、部署和有意的 warm start。
