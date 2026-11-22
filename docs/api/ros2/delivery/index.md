# fly_ruler_ros2.delivery

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

模型工程交付：生成、构建、部署；进程管理交给 ROS。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`generate_project`](#generate_project) | 函数 | 本页     |
| [`build_project`](#build_project)       | 函数 | 本页     |
| [`deploy_artifact`](#deploy_artifact)   | 函数 | 本页     |
| [`deliver_model`](#deliver_model)       | 函数 | 本页     |
| [`TargetProfile`](#targetprofile)       | 类   | 本页     |
| [`BuildOptions`](#buildoptions)         | 类   | 本页     |
| [`BuildArtifact`](#buildartifact)       | 类   | 本页     |
| [`DeploymentTarget`](#deploymenttarget) | 类   | 本页     |
| [`Deployment`](#deployment)             | 类   | 本页     |
| [`Delivery`](#delivery)                 | 类   | 本页     |

## 定义

<a id="generate_project"></a>

### `generate_project`

```python
def generate_project(model: ModelProgram | TargetProgram[object] | SourceProject, *, output_dir: Path, package_name: str, overwrite: bool = False, parents: bool = False) -> Path
```

装配 native、ament、具体节点绑定及标准 launch 源码。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>ModelProgram \| TargetProgram[object] \| SourceProject</code> | <code>—</code> | 模型程序、CasADi 目标或已有 C++ SourceProject。 |
| <code>output_dir</code> | <code>Path</code> | <code>—</code> | 模型包目录；返回绝对路径，不覆盖外层用户文件。 |
| <code>package_name</code> | <code>str</code> | <code>—</code> | 小写字母开头、只含小写字母/数字/下划线的 ROS 包名。 |
| <code>overwrite</code> | <code>bool</code> | <code>False</code> | 更新 native 与机器生成绑定；外层 CMake/节点/launch 保留。 |
| <code>parents</code> | <code>bool</code> | <code>False</code> | 是否创建缺失的父目录。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Path</code> | 可由 colcon 构建的包。默认安装模型库；显式 FR_BUILD_ROS_NODE=ON |
| <code>Path</code> | 手动构建节点须在工作区或 overlay 提供 runtime 与 interfaces； |
| <code>Path</code> | build_project 可从发行包一并构建。 |

**异常**

| 类型                         | 说明                       |
| ---------------------------- | -------------------------- |
| <code>ValueError</code>      | 包名或输入产物种类不合法。 |
| <code>FileExistsError</code> | 非空输出且未允许更新。     |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_generate.py:49`

<a id="build_project"></a>

### `build_project`

```python
def build_project(project_dir: Path, *, output_dir: Path, options: BuildOptions) -> BuildArtifact
```

在独立目录运行 colcon，不修改工程、不启动节点。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>project_dir</code> | <code>Path</code> | <code>—</code> | 一个具有 package.xml/CMakeLists.txt 的 ament 包。 |
| <code>output_dir</code> | <code>Path</code> | <code>—</code> | 空的构建工作区，内含 build/log/install。 |
| <code>options</code> | <code>BuildOptions</code> | <code>—</code> | 原生、Docker 或真交叉工具链及目标环境。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>BuildArtifact</code> | 已保存 manifest 的 merged install 产物，可从路径恢复。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 工程/目标不匹配，或编译出的 ELF 架构错误。 |
| <code>FileExistsError</code> | 输出非空；旧 CMake 缓存不被隐式复用。 |
| <code>subprocess.CalledProcessError</code> | colcon 或环境探测失败，保留 stdout/stderr。 |
| <code>subprocess.TimeoutExpired</code> | 外部命令执行超过构建选项指定的超时。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_build.py:75`

<a id="deploy_artifact"></a>

### `deploy_artifact`

```python
def deploy_artifact(artifact: BuildArtifact, *, target: DeploymentTarget) -> Deployment
```

安装已保存产物到空目录，不执行 ros2 launch 或生命周期转换。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>artifact</code> | <code>BuildArtifact</code> | <code>—</code> | 带 manifest 的 merged install 树；不需要 core。 |
| <code>target</code> | <code>DeploymentTarget</code> | <code>—</code> | 本地、SSH 目录，或本地/SSH Docker 主机上的目录和运行镜像。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Deployment</code> | 实际部署位置。容器部署只有同时安装节点和标准 launch 才生成 |
| <code>Deployment</code> | compose.json，用户自行启动。 |

**异常**

| 类型                                       | 说明                           |
| ------------------------------------------ | ------------------------------ |
| <code>FileExistsError</code>               | 本地目标非空。                 |
| <code>ValueError</code>                    | 产物描述/目标不匹配。          |
| <code>subprocess.CalledProcessError</code> | 远端环境或传输失败，保留诊断。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:132`

<a id="deliver_model"></a>

### `deliver_model`

```python
def deliver_model(model: ModelProgram | TargetProgram[object] | SourceProject, *, output_dir: Path, package_name: str, build_dir: Path, build_options: BuildOptions, deploy_target: DeploymentTarget) -> Delivery
```

依次生成、构建、部署；任一阶段失败即停止，保留已完成阶段。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>ModelProgram \| TargetProgram[object] \| SourceProject</code> | <code>—</code> | 可导出模型或已恢复源码工程。 |
| <code>output_dir</code> | <code>Path</code> | <code>—</code> | ROS 工程目录。 |
| <code>package_name</code> | <code>str</code> | <code>—</code> | ROS 包名。 |
| <code>build_dir</code> | <code>Path</code> | <code>—</code> | 独立构建目录。 |
| <code>build_options</code> | <code>BuildOptions</code> | <code>—</code> | 已配置工具链和目标。 |
| <code>deploy_target</code> | <code>DeploymentTarget</code> | <code>—</code> | 空的部署目标。 |

**返回**

| 类型                  | 说明                                  |
| --------------------- | ------------------------------------- |
| <code>Delivery</code> | 各阶段结果；启动交给标准 ROS launch。 |

**异常**

| 类型                                       | 说明                           |
| ------------------------------------------ | ------------------------------ |
| <code>FileExistsError</code>               | 任一阶段拒绝覆盖现有输出。     |
| <code>ValueError</code>                    | 模型、构建目标或部署配置无效。 |
| <code>subprocess.CalledProcessError</code> | 构建或部署所用的外部命令失败。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_compose.py:48`

<a id="targetprofile"></a>

### `TargetProfile`

```python
class TargetProfile(architecture: Literal['amd64', 'arm64'], os: Literal['ubuntu24.04'] = 'ubuntu24.04', ros_distribution: Literal['jazzy'] = 'jazzy')
```

安装产物要求的 Linux 环境；不表示构建主机的平台。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>architecture</code> | <code>Literal['amd64', 'arm64']</code> | Linux 目标架构。 |
| <code>os</code> | <code>Literal['ubuntu24.04']</code> | 目标 Ubuntu 版本。 |
| <code>ros_distribution</code> | <code>Literal['jazzy']</code> | 目标 ROS 2 发行版。 |

<a id="targetprofile-architecture"></a>

#### `architecture`

```python
architecture: Literal['amd64', 'arm64']
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:23`

<a id="targetprofile-os"></a>

#### `os`

```python
os: Literal['ubuntu24.04'] = 'ubuntu24.04'
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:24`

<a id="targetprofile-ros_distribution"></a>

#### `ros_distribution`

```python
ros_distribution: Literal['jazzy'] = 'jazzy'
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:25`

<a id="targetprofile-to_dict"></a>

#### `to_dict`

```python
def to_dict() -> dict[str, JsonValue]
```

返回可写入 manifest 的目标条件。

**返回**

| 类型                              | 说明                   |
| --------------------------------- | ---------------------- |
| <code>dict[str, JsonValue]</code> | 可序列化的 JSON 映射。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:36`

<a id="targetprofile-__init__"></a>

#### `__init__`

```python
def __init__(architecture: Literal['amd64', 'arm64'], os: Literal['ubuntu24.04'] = 'ubuntu24.04', ros_distribution: Literal['jazzy'] = 'jazzy') -> None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py`

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:13`

<a id="buildoptions"></a>

### `BuildOptions`

```python
class BuildOptions(target: TargetProfile, backend: Literal['native', 'docker', 'docker-cross'] = 'native', image: str | None = None, toolchain: Path | None = None, timeout: float = 600.0, build_node: bool = False)
```

构建执行方式；docker-cross 要求宿主可读的 CMake 工具链文件。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>target</code> | <code>TargetProfile</code> | 安装产物要求的环境。 |
| <code>backend</code> | <code>Literal['native', 'docker', 'docker-cross']</code> | 本地、同架构容器或交叉编译容器。 |
| <code>image</code> | <code>str \| None</code> | Docker 构建镜像。 |
| <code>toolchain</code> | <code>Path \| None</code> | 交叉构建使用的 CMake 工具链文件。 |
| <code>timeout</code> | <code>float</code> | 构建超时，单位秒。 |
| <code>build_node</code> | <code>bool</code> | 是否构建并安装 ROS 节点。 |

<a id="buildoptions-target"></a>

#### `target`

```python
target: TargetProfile
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_build.py:30`

<a id="buildoptions-backend"></a>

#### `backend`

```python
backend: Literal['native', 'docker', 'docker-cross'] = 'native'
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_build.py:31`

<a id="buildoptions-image"></a>

#### `image`

```python
image: str | None = None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_build.py:32`

<a id="buildoptions-toolchain"></a>

#### `toolchain`

```python
toolchain: Path | None = None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_build.py:33`

<a id="buildoptions-timeout"></a>

#### `timeout`

```python
timeout: float = 600.0
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_build.py:34`

<a id="buildoptions-build_node"></a>

#### `build_node`

```python
build_node: bool = False
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_build.py:35`

<a id="buildoptions-__init__"></a>

#### `__init__`

```python
def __init__(target: TargetProfile, backend: Literal['native', 'docker', 'docker-cross'] = 'native', image: str | None = None, toolchain: Path | None = None, timeout: float = 600.0, build_node: bool = False) -> None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_build.py`

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_build.py:17`

<a id="buildartifact"></a>

### `BuildArtifact`

```python
class BuildArtifact(install_dir: Path, package_name: str, target: TargetProfile, project_key: str | None = None, node_available: bool = False)
```

经过安装与架构检查的产物；路径指向 merged install 前缀。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>install_dir</code> | <code>Path</code> | 可搬迁的 merged install 前缀。 |
| <code>package_name</code> | <code>str</code> | 已安装的 ROS 包名。 |
| <code>target</code> | <code>TargetProfile</code> | 运行该产物所需的目标条件。 |
| <code>project_key</code> | <code>str \| None</code> | 生成工程身份；手写工程可为空。 |
| <code>node_available</code> | <code>bool</code> | 是否安装了 model_node；容器部署另行检查 launch。 |

<a id="buildartifact-install_dir"></a>

#### `install_dir`

```python
install_dir: Path
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:61`

<a id="buildartifact-package_name"></a>

#### `package_name`

```python
package_name: str
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:62`

<a id="buildartifact-target"></a>

#### `target`

```python
target: TargetProfile
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:63`

<a id="buildartifact-project_key"></a>

#### `project_key`

```python
project_key: str | None = None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:64`

<a id="buildartifact-node_available"></a>

#### `node_available`

```python
node_available: bool = False
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:65`

<a id="buildartifact-to_dict"></a>

#### `to_dict`

```python
def to_dict() -> dict[str, JsonValue]
```

返回 CLI 结果；install_dir 是当前绝对路径。

**返回**

| 类型                              | 说明                   |
| --------------------------------- | ---------------------- |
| <code>dict[str, JsonValue]</code> | 可序列化的 JSON 映射。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:67`

<a id="buildartifact-read"></a>

#### `read`

```python
def read(install_dir: Path) -> Self
```

从已搬迁安装树恢复并检查 ament 包；无需 core 或原构建目录。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>install_dir</code> | <code>Path</code> | <code>—</code> | 待恢复的本地安装前缀。 |

**返回**

| 类型              | 说明                                 |
| ----------------- | ------------------------------------ |
| <code>Self</code> | 校验后的安装描述，包含实际安装位置。 |

**异常**

| 类型                           | 说明                                    |
| ------------------------------ | --------------------------------------- |
| <code>FileNotFoundError</code> | 安装文件或 manifest 缺失。              |
| <code>ValueError</code>        | manifest 无效，或文件引用越出安装前缀。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:81`

<a id="buildartifact-__init__"></a>

#### `__init__`

```python
def __init__(install_dir: Path, package_name: str, target: TargetProfile, project_key: str | None = None, node_available: bool = False) -> None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py`

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_artifact.py:49`

<a id="deploymenttarget"></a>

### `DeploymentTarget`

```python
class DeploymentTarget(root: Path, transport: Literal['local', 'ssh', 'container'] = 'local', host: str | None = None, image: str | None = None)
```

安装目标；SSH/container 的 root 是目标侧绝对路径，不在本地 resolve。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>root</code> | <code>Path</code> | 安装根目录；SSH 目标解释为远端绝对路径。 |
| <code>transport</code> | <code>Literal['local', 'ssh', 'container']</code> | 本地、SSH 或容器交付。 |
| <code>host</code> | <code>str \| None</code> | SSH 主机名或 user@host。 |
| <code>image</code> | <code>str \| None</code> | 容器部署时的目标运行镜像。 |

<a id="deploymenttarget-root"></a>

#### `root`

```python
root: Path
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:31`

<a id="deploymenttarget-transport"></a>

#### `transport`

```python
transport: Literal['local', 'ssh', 'container'] = 'local'
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:32`

<a id="deploymenttarget-host"></a>

#### `host`

```python
host: str | None = None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:33`

<a id="deploymenttarget-image"></a>

#### `image`

```python
image: str | None = None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:34`

<a id="deploymenttarget-to_dict"></a>

#### `to_dict`

```python
def to_dict() -> dict[str, JsonValue]
```

返回不包含凭据的部署位置。

**返回**

| 类型                              | 说明                   |
| --------------------------------- | ---------------------- |
| <code>dict[str, JsonValue]</code> | 可序列化的 JSON 映射。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:64`

<a id="deploymenttarget-__init__"></a>

#### `__init__`

```python
def __init__(root: Path, transport: Literal['local', 'ssh', 'container'] = 'local', host: str | None = None, image: str | None = None) -> None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py`

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:20`

<a id="deployment"></a>

### `Deployment`

```python
class Deployment(install_dir: Path, package_name: str, target: DeploymentTarget)
```

已经安装的产物及其目标；不拥有进程或运行状态。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>install_dir</code> | <code>Path</code> | 部署后的安装前缀。 |
| <code>package_name</code> | <code>str</code> | 已部署的 ROS 包名。 |
| <code>target</code> | <code>DeploymentTarget</code> | 实际部署位置和运行环境。 |

<a id="deployment-install_dir"></a>

#### `install_dir`

```python
install_dir: Path
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:88`

<a id="deployment-package_name"></a>

#### `package_name`

```python
package_name: str
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:89`

<a id="deployment-target"></a>

#### `target`

```python
target: DeploymentTarget
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:90`

<a id="deployment-to_dict"></a>

#### `to_dict`

```python
def to_dict() -> dict[str, JsonValue]
```

返回部署结果，供 CLI 保存或显示。

**返回**

| 类型                              | 说明                   |
| --------------------------------- | ---------------------- |
| <code>dict[str, JsonValue]</code> | 可序列化的 JSON 映射。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:92`

<a id="deployment-read"></a>

#### `read`

```python
def read(root: Path) -> Self
```

恢复本地部署描述；远端描述通过 deploy 的 JSON 结果定位。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>root</code> | <code>Path</code> | <code>—</code> | 待恢复的本地安装前缀。 |

**返回**

| 类型              | 说明                                 |
| ----------------- | ------------------------------------ |
| <code>Self</code> | 校验后的安装描述，包含实际安装位置。 |

**异常**

| 类型                           | 说明                               |
| ------------------------------ | ---------------------------------- |
| <code>FileNotFoundError</code> | 安装文件或 manifest 缺失。         |
| <code>ValueError</code>        | manifest、产物布局或目标平台无效。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:104`

<a id="deployment-__init__"></a>

#### `__init__`

```python
def __init__(install_dir: Path, package_name: str, target: DeploymentTarget) -> None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py`

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_deploy.py:78`

<a id="delivery"></a>

### `Delivery`

```python
class Delivery(project_dir: Path, artifact: BuildArtifact, deployment: Deployment)
```

组合交付结果；没有启动动作。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>project_dir</code> | <code>Path</code> | 已生成的源码工程根目录。 |
| <code>artifact</code> | <code>BuildArtifact</code> | 构建并检查后的安装产物。 |
| <code>deployment</code> | <code>Deployment</code> | 已部署位置，不代表进程已经启动。 |

<a id="delivery-project_dir"></a>

#### `project_dir`

```python
project_dir: Path
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_compose.py:31`

<a id="delivery-artifact"></a>

#### `artifact`

```python
artifact: BuildArtifact
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_compose.py:32`

<a id="delivery-deployment"></a>

#### `deployment`

```python
deployment: Deployment
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_compose.py:33`

<a id="delivery-to_dict"></a>

#### `to_dict`

```python
def to_dict() -> dict[str, JsonValue]
```

返回各阶段实际结果。

**返回**

| 类型                              | 说明                   |
| --------------------------------- | ---------------------- |
| <code>dict[str, JsonValue]</code> | 可序列化的 JSON 映射。 |

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_compose.py:35`

<a id="delivery-__init__"></a>

#### `__init__`

```python
def __init__(project_dir: Path, artifact: BuildArtifact, deployment: Deployment) -> None
```

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_compose.py`

实现位置：`packages/fly_ruler_ros2/python/fly_ruler_ros2/delivery/_compose.py:21`
