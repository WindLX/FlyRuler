---
id: IM-56
kind: work
group: stick
title: 准备fly_stick v0.1.2发行
status: done
completion_note: fly_stick 0.1.2 本地发行候选已准备并验收，未推送tag或上传；真机及其他平台尚未实测。
completion_evidence: build/reports/stick-012/final-evidence.json；Cargo.toml/Cargo.lock/pyproject.toml/uv.lock一致；just check/test（Rust30/Python8）；Linux manylinux_2_28构建、glibc2.28隔离安装；CI/CD静态复核。
parent: IM-1
---

## 目标

将已修复并验收的fly_stick设备池契约整理为v0.1.2发行候选，同步版本、发行说明与安装使用指引，复核现有tag触发CI/CD。

## 验收

Cargo/Python元数据/锁文件版本一致为0.1.2；真实Linux本地wheel构建与隔离安装、无硬件测试通过，发行说明准确描述button_mode、完整快照、停止/重置、匹配和取消语义。实际推送tag和上传以用户后续确认范围为准，不以准备完成表示已经发布。

## 当前下一步

本事项已完成并归档。原下一步与能力边界保留在历史进展；新需求或环境敏感验证以独立事项接续，不重新打开已交付范围。

## 进展

2026-10-02：用户提出修复完成后准备v0.1.2；IM-45最终Rust30与Python8无硬件回归通过，真机尚未测试。当前Cargo.toml、pyproject.toml及uv.lock仍为0.1.1，release.yml已有版本tag触发的PyPI/GitHub Release流程。此前没有同范围work，已查重。
版本及四份元数据/锁文件已同步 0.1.2；just check/test 通过（Rust 30、Python 8），Linux manylinux_2_28 wheel 在 glibc 2.28 容器中构建并隔离安装，类型文件和无设备生命周期验收通过。证据：build/reports/stick-012/final-evidence.json。真机和其他平台未实测。
协调者只读复核 CI/CD：分支 push/PR 仅校验，版本 tag 先检查四份版本再构建发布；本轮没有触发工作流或外部写入。

## 历史进展

归档时保留原下一步：本轮准备完成。实际 tag 推送、PyPI/GitHub Release 上传待后续授权；由 hosted CI 验证 Linux arm64，真机回归另行执行。
