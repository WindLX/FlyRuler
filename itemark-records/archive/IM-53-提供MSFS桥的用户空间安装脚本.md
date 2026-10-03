---
id: IM-53
kind: work
group: proto
title: 提供MSFS桥的用户空间安装脚本
status: done
completion_note: install-msfs.sh 一步装到用户空间：版本目录 + current 软链、两份配置、命令、可选 systemd user unit；卸载与 --purge 都实测过，文档与 Release 资产同步。
completion_evidence: sandbox install→uninstall→purge 三路径 exit 0；systemctl --user start fly-ruler-msfs 到 active 且日志出现 SimConnect connected；子仓 run 37007258676/37007935671/37008550357/37009517413 全绿。
parent: IM-1
---

## 目标

让用户不必手工下载压缩包、找 Proton 前缀、自己拼启动命令：一条 `curl ... | bash` 就把 GitHub Release 里的 MSFS 桥装进用户空间，像常见命令行工具那样有固定的程序目录、配置目录、工作目录与日志出口，并且能干净卸载；想要常驻的人可以额外拿到一个 systemd user unit。

桥本身不是常驻服务：它要通过 SimConnect 驱动已经进入 Free Flight 的 MSFS 2024，因此安装脚本只负责把文件放到位、把命令与配置写好，平时是「先启动模拟器，再运行 `fly-ruler-msfs`，收工按 Ctrl-C」。

## 范围

- `packages/fly_ruler_proto/scripts/install-msfs.sh`：安装与卸载合一，默认从 `releases/latest` 取 `fly-ruler-msfs-windows-x86_64.zip`，`--version` 钉版本；参数面 `--version/--prefix/--appid/--with-service/--uninstall/--purge/--dry-run/--yes/--skip-checks/--strict`；拒绝 root，不调用 sudo 与包管理器。
- 目录与文件：程序 `${XDG_DATA_HOME:-~/.local/share}/fly-ruler-msfs/{versions/<tag>,current,bin,sessions}`、配置 `${XDG_CONFIG_HOME:-~/.config}/fly-ruler-msfs/fly-ruler-msfs.toml`、工作目录 `${XDG_STATE_HOME:-~/.local/state}/fly-ruler-msfs`、命令 `~/.local/bin/fly-ruler-msfs`、unit `~/.config/systemd/user/fly-ruler-msfs.service`。
- 升级用 `versions/<tag>` 加 `current` 软链做原子替换；unit 只写文件、不带 `[Install]` 段，既不 enable 也不 start。
- `packages/fly_ruler_proto/bindings/msfs/fly-ruler-msfs.dev.toml`：源码树内的开发配置（相对路径），`just _msfs-run` 通过 `--config` 使用它；发布 zip 里的 `fly-ruler-msfs.example.toml` 仍是模板。
- 源码默认日志级别 `warn` 改 `info`：`core/src/config.rs`、`core/src/logging.rs`、`bindings/msfs/src/config.rs`、`server/src/config.rs`。
- 文档：`docs/guide/01-install.md`、`docs/guide/02-quickstart.md`、`docs/guide/07-troubleshooting.md`、`bindings/msfs/README.md`、`RELEASING.md`、子仓 `AGENTS.md`，三处都要写明「不是常驻服务、先启动 MSFS」。
- `.github/workflows/release.yml`：把 `scripts/install-msfs.sh` 作为 Release 资产发布，作为「连脚本一起钉住版本」的入口；用户文档主推主干上的 raw 地址，因此安装不再依赖某个 Release 是否带了脚本。

## 验收

- `bash -n scripts/install-msfs.sh` 通过，`--help`、`--dry-run` 正常；`--dry-run` 能从 GitHub API 解析出最新 tag 并列出全部动作而不改磁盘。
- 全新用户空间执行安装后，程序目录、`current` 软链、命令、配置、工作目录、`sessions` 全部就位；配置里的路径全是绝对路径。
- 运行 `fly-ruler-msfs` 能在 Proton 前缀里启动桥并附着 SimConnect，`curl http://127.0.0.1:18003/api/v1/health` 返回 `protocol_version` 与发行版本一致。
- `--with-service` 写出的 unit 可以 `systemctl --user start` 到 active 并同样附着 SimConnect，`stop` 后回到 inactive。
- `--uninstall` 保留配置、日志与会话数据；`--uninstall --purge` 全部删除。
- `just check` 与 `just test` 通过；主干上的 raw 地址能取到脚本，且 Release 资产里的脚本与仓库同源。

## 当前下一步

本事项已完成并归档。原下一步与能力边界保留在历史进展；新需求或环境敏感验证以独立事项接续，不重新打开已交付范围。

## 进展

- 设计讨论按用户要求分两轮走完：第 1 轮定范围（只装桥、只 Linux+Proton）、平台前提、生命周期（命令 + 可选 unit，非常驻）、目录布局、分发与版本、卸载语义、默认配置与源码日志级别、前置检查只警告；第 2 轮定开发配置与用户配置分离、unit 形态、`versions/` 升级策略、参数面与退出码、写回实测的边界、文档清单与监听地址。
- `scripts/install-msfs.sh` 落地（约 526 行，已 `chmod +x`），`bash -n`、`--help`、`--dry-run`（解析出 `v0.4.0` 并检测到 MSFS 目录）通过。
- 真机安装测试通过：默认路径下装出 `~/.local/share/fly-ruler-msfs/{bin,current→versions/v0.4.0,sessions,versions/v0.4.0}` 与 `~/.local/bin/fly-ruler-msfs` 软链；沙箱 `HOME=/tmp/fr-test-home` 里 install → `--uninstall`（保留配置/会话/state）→ `--uninstall --purge`（全部删除）符合预期。
- systemd user unit 实测：`systemctl --user start fly-ruler-msfs` 后 14 秒 `is-active=active`，journal 显示 `config_path=Some("/home/windlx/.config/fly-ruler-msfs/fly-ruler-msfs.toml")`、两个端口绑定、`SimConnect connected; waiting for a valid FlyRuler aircraft state`，健康检查返回 `protocol_version":"0.4.0`；`stop` 后 inactive。
- 写回链路实测（用户授权后）：`protontricks-launch --appid 2537590 .../fly-ruler-msfs-bridge.exe --log-level info --web-root web/dist --data-root sessions` 加 `examples/02_control_msfs.py --duration 15 --gear-cycle 0`，桥日志出现 `selected FlyRuler aircraft`、每 5 秒的平滑统计与结束时的 `aircraft despawned; releasing MSFS motion`，`/api/v1/status` 显示 `state_count=901`，即 client→UDP→内核→SimConnect→MSFS 全链路可用。
- 默认日志级别改为 `info` 后 `just check` 全部通过（clippy、ruff、mypy、prettier、eslint、前端 22 项测试与构建）。
- 修掉一处脚本缺陷：`trap 'rm -rf "$tmp_dir"' EXIT` 里的 `tmp_dir` 是 `main` 的局部变量，EXIT 时已出作用域会触发 `未绑定的变量`，改为在注册 trap 时立即展开。
- 文档与发布链路落地：`docs/guide/{01-install,02-quickstart,07-troubleshooting}.md`、`bindings/msfs/README.md`、`RELEASING.md`、子仓 `AGENTS.md` 都写了安装/卸载与开发配置，三处点明「桥不是常驻服务、先启动 MSFS」；`release.yml` 的 `github-release` job 补 `actions/checkout@v4` 与把脚本拷进 `release-artifacts/` 的步骤；`just check` 新增 `_check-scripts`（`bash -n` 校验仓库内 shell 脚本）。
- 提交 `42ce6a2` 已推送，CI run `37007258676` 全绿（含 clippy、ruff、mypy、prettier、eslint、前端测试与构建）。
- 按用户追问修掉配置模板的跨源白名单：三份模板（安装脚本生成的用户配置、`bindings/msfs/fly-ruler-msfs.example.toml`、`server/fly-ruler-server.example.toml`）不再手写 Vite 的 5173 两条来源——控制台由桥/服务端自己托管、与 API 同源，本不需要跨源条目，而 `cors_origins` 写出即整体替换内置白名单（`server/src/config.rs:174-179`、`bindings/msfs/src/config.rs:231-236`），写两条反而挤掉内置的 3000/8000/18003（内置清单在 `core/src/config.rs:217-228`）；`docs/guide/08-standalone-server.md` 同步改写。提交 `b7d90cd`。
- 用户随后指出「dev 需要 cors_origins」：`bindings/msfs/fly-ruler-msfs.dev.toml` 保留显式 `cors_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]` 并加注释说明——`web/vite.config.ts` 的 dev server 默认把 `/api` 代理到 `127.0.0.1:18003`、前端注入的 `api_base_url` 是相对 `/api/v1`，所以浏览器停留在 5173、代理路径不需要 CORS；只有前端直连管理面（绝对地址）时才用得上这份清单。实测（`protontricks-launch` 带该配置起桥后 curl 预检）：`Origin: http://localhost:5173` → `access-control-allow-origin: http://localhost:5173`，`Origin: http://example.test` → 不返回 allow-origin。
- 用户指出安装脚本不该只能从 Release 资产拿，并要 README 补安装说明：主推地址改成主干 `https://raw.githubusercontent.com/WindLX/fly_ruler_proto/main/scripts/install-msfs.sh`（仓库是 public，`main` 上脚本 16927 字节可查），标签地址与同 Release 资产地址作为按版本钉住的替代写法，写进 `docs/guide/01-install.md`、`docs/guide/07-troubleshooting.md`、`bindings/msfs/README.md`、`scripts/install-msfs.sh` 头部注释、`RELEASING.md`（资产行与发布后核对）与 `AGENTS.md`（资产规则措辞）；`packages/fly_ruler_proto/README.md` 的「安装」段补上桥的一条命令安装、目录、常用选项与「不是常驻服务」。顺带修掉主站文档门报的 11 条死链（`docs/dev/advanced/*.md` 里 `../01-architecture.md` 这类上跳相对链接被 VitePress include 插件重写成相对壳页的地址、落在 srcDir 之外），改成行内代码路径并把该约束写进 `AGENTS.md`；提交 `1f9c4f4`。修完后 `cd docs && just _build && just _links` 通过（`Checked 167 formal pages，其中 31 页来自子模块文档事实源`）。
- 同一次配置追问还暴露并修掉一个真 bug：`check_environment` 里 `free_kb="$(df -Pk "$HOME" | awk …)"` 在 `HOME` 不存在时因 `set -o pipefail` 返回非零、被 `set -e` 直接掐断安装（沙箱全新的 `HOME` 必现，退出码 1、无任何提示）；改成失败即跳过磁盘提醒。修后沙箱 `HOME=/tmp/fr-cors-test` 全新安装退出 0，生成的配置被桥接受：`protontricks-launch … --config <生成的 toml>` 日志出现 `MSFS bridge configuration loaded config_path=Some(...)`、两个端口绑定与 `SimConnect connected`。

## 历史进展

归档时保留原下一步：- 回填 `just check`/`just test` 与 CI 结论（提交 `1f9c4f4` 的 run 待出）；已发布的 `v0.4.0` 缺 `install-msfs.sh` 资产这件事已不再阻塞文档——主推地址改成主干 raw 后不需要补传，是否顺手补传由用户决定。
