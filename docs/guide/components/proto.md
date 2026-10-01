# proto：与可视化工具的实时桥接

`fly_ruler_proto` 是 FlyRuler 的 protobuf over UDP 桥接层。仿真进程把飞机状态、事件与遥测推给 UDP 服务端，可视化端（Godot 运行时插件或 Web 控制台）从同一服务端读取数据并渲染。wire schema 定义在 `packages/fly_ruler_proto/core/proto/fly_ruler.proto`，Rust、Python 与 Godot 绑定共享这一份定义。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 在 Python 里把仿真状态推到可视化端 | `fly_ruler_proto_python.FlyRulerClient` |
| 手工构造一条飞机状态 | `fly_ruler_proto_python.create_aircraft_state` |
| 描述一路遥测流的字段与类型 | `TelemetryStreamSchema`、`TelemetryField`、`TelemetryValueType` |
| 读取协议版本 | `PROTOCOL_VERSION`、`get_protocol_version` |
| 在 Godot 中直接消费数据 | `toolkit/fly-ruler-viz/addons/fly_ruler_proto/` 的 `FlyRulerRuntime` 节点 |
| 单独跑一个 UDP 加 HTTP 控制台的服务端 | `packages/fly_ruler_proto/server/`，命令 `just run-server` |

## 安装

Python 绑定用 maturin 编译 Rust 扩展，要求 Python 3.12 以上，发行名与导入名都是 `fly_ruler_proto_python`：

```bash
cd packages/fly_ruler_proto
just setup-python
just build-python-dev
```

`just setup-python` 在 `packages/fly_ruler_proto/bindings/python/` 下同步 uv 环境，`just build-python-dev` 把编译产物装进该环境；导入时真正加载的是 `fly_ruler_proto_python._core`。

其他项目按可编辑依赖引用这个包：

```bash
uv run --with-editable packages/fly_ruler_proto/bindings/python your_script.py
```

Godot 侧不经过 Python，直接把 GDExtension addon 安装进工程：

```bash
bash packages/fly_ruler_proto/bindings/godot/scripts/install_addon.sh "$GODOT_PROJECT_DIR" debug
```

服务端进程从子模块目录启动，可以带配置文件：

```bash
cd packages/fly_ruler_proto
just run-server --config server/fly-ruler-server.example.toml
```

## 使用范式

`FlyRulerClient` 的构造函数完成连接、握手与 spawn，一架飞机对应一个实例，连接地址写作 `host:port`。退出上下文管理器或调用 `close()` 时补发 despawn 并停掉后台任务。

```python
from fly_ruler_proto_python import (
    FlyRulerClient,
    TelemetryField,
    TelemetryStreamSchema,
    TelemetryValueType,
    create_aircraft_state,
)

engine = TelemetryStreamSchema(
    "engine",
    [
        TelemetryField("n1", label="N1", unit="%", value_type=TelemetryValueType.F64),
        TelemetryField("fuel", label="Fuel", unit="kg", value_type=TelemetryValueType.I64),
        TelemetryField("afterburner", label="AB", value_type=TelemetryValueType.Bool),
    ],
    name="Engine",
    nominal_rate_hz=10.0,
)

with FlyRulerClient(
    "127.0.0.1:18002",
    "F-16",
    initial_state=create_aircraft_state(
        position=(0.0, 0.0, -1000.0), velocity=(200.0, 0.0, 0.0)
    ),
    heartbeat_interval_secs=1.0,
    telemetry_schemas=(engine,),
) as aircraft:
    print(aircraft.client_uuid, aircraft.aircraft_uuid)

    aircraft.update_state(
        create_aircraft_state(position=(10.0, 0.0, -1000.0)),
        timestamp=0.0,
    )
    aircraft.create_event("missile_launch", timestamp=0.5)
    aircraft.publish_telemetry("engine", [0.92, 3200, True], timestamp=0.5)
```

### 状态与事件

`update_state` 推一帧完整状态，`create_event` 发一条自定义事件，两者都接受可选时间戳。`timestamp` 与 `spawn_timestamp` 取有限秒数，填 Unix 墙钟或从零起的仿真时钟都可以，同一会话保持一致基准即可；省略时不带来源时间戳，`NaN` 与 `Inf` 会被拒绝。

`despawn` 幂等，重复调用不会重发；`close()` 会先补发一条 `despawn(reason="client_close")`，再停掉心跳与后台任务。上下文管理器退出时执行同一条清理路径。

### 遥测

遥测流必须在构造时通过 `telemetry_schemas` 登记，`publish_telemetry` 按登记时的字段顺序传值：值的数量不符抛 `ValueError`，类型不符抛 `TypeError`，未登记的流名抛 `KeyError`。序号由客户端按流递增，随每帧一起发出。

### UDP 语义

> [!NOTE]
> 传输走无连接的 UDP，没有重传与有序保证。服务端按 `heartbeat_timeout_secs`（默认 15 秒）判定会话过期并清理，推送侧按 `heartbeat_interval_secs` 发心跳维持会话，所以高频状态流允许偶发丢帧。

## 示例

仓库里可运行的 proto 相关脚本：

- `packages/fly_ruler_proto/bindings/python/examples/demo_client.py`：沿水平圆飞行的演示客户端，在 `packages/fly_ruler_proto/bindings/python/` 下用 `uv run python examples/demo_client.py` 启动。
- `packages/fly_ruler_proto/bindings/python/examples/demo_msfs_client.py`：MSFS 侧客户端，命令 `just example-msfs`。
- `packages/fly_ruler_proto/bindings/python/examples/demo_msfs_ai_client.py`：带 AI 控制的 MSFS 客户端，命令 `just example-msfs-ai`。
- `models/fr_gtm/examples/fly_stick_gtm.py`：用手柄驾驶 GTM 并把状态与扳机事件推给 proto，命令 `cd models/fr_gtm && just example-fly-stick`（加 `--no-proto` 可关掉推送）。
- `toolkit/fly-ruler-viz/addons/fly_ruler_proto/fly_ruler_runtime_example.gd`：Godot 侧运行时节点示例。

`docs/examples/` 目录里没有 proto 脚本，上面的最小流程是从这些示例中概括出来的。

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 握手被拒并报 `PROTOCOL_VERSION_MISMATCH` | 服务端用严格相等判定版本（`hs.version == PROTOCOL_VERSION`），两侧必须完全一致；把客户端与服务端升级到同一版本 |
| 连不上服务端 | Python 侧地址默认 `127.0.0.1:18002`，服务端默认监听 `0.0.0.0:18002`；确认地址写作 `host:port` 且端口可达 |
| 状态流收不到 | UDP 是 best-effort；确认心跳间隔小于服务端超时（默认 15 秒），并检查防火墙是否放行 UDP |
| 遥测发布报错 | 流名必须已在 `telemetry_schemas` 中登记且唯一；值的数量与类型必须匹配字段声明顺序 |
| 退出后服务端仍留着飞机 | 使用 `with` 或显式调用 `close()`；析构时的清理属于尽力而为 |
| 时间戳相关报错 | `timestamp` 与 `spawn_timestamp` 必须是有限秒数；仿真时间可以用负数 |
| 会话被反复重建 | 会话按 `client_uuid` 去重，同一 UUID 从新地址出现会替换旧地址；确认没有多个进程复用同一个客户端标识 |

## 相关页面

- [proto 实现](../../dev/components/proto.md)：协议分层、公开接口与扩展点
- [Python API 参考](../../api/proto/index.md)：`fly_ruler_proto_python` 的全部签名
- [用户手册首页](../index.md)：组件在整体架构中的位置
