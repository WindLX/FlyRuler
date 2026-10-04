---
id: IM-116
kind: work
group: gtm
title: fr_gtm 全量回归与门禁收尾
status: done
completion_note: 在最终 diff 上跑完 fr_gtm 全量单测、静态检查、示例与 docs 门禁，未创建分支/提交/标签。
completion_evidence: tests/test_engine_lag.py 12、test_system.py、test_reference.py 11、test_config.py 14、test_stick_input.py 1、test_proto_projection.py 5、test_backends.py（jax 未装跳过 5）全部 exit 0；六个离线示例与 ground_operations.py --duration 0.01、fly_stick_gtm.py --dry-run --no-stick --no-proto 全部 exit 0；ruff check/format --check 通过；mypy 30 文件 0 错；docs 的 just api、just _drift、just check 全部 exit 0。
---

## 目标

在最终 diff 上跑完整门禁并确认没有残留的旧结构引用。

## 验收

`just -f models/fr_gtm/justfile check`、`test`、`test-examples`、`test-examples-stick` 全部通过；`just -f docs/justfile check` 通过；不创建分支、不提交、不打标签。

## 当前下一步

依赖 ticket 02–05 完成后推进。

## 进展

- 2026-10-04：全量门禁在最终 diff 上通过；单测用 uv run --project ../.. --no-sync 直接跑（避免重建并发改动的 core），另在 HEAD 冻结副本上复跑一遍，两者结果一致。
