---
id: IM-88
kind: term
group: std
title: 列名契约 category:path[index]
aliases: category:name、列名、变量列
source: python/fly_ruler_std/runtime/record/layout.py:130,225-240；docs/guide/runtime/recording.md:75
---

## 定义

记录的 Parquet 列名形如 `category:name[index]`（文档写作 `类别:完整路径[分量]`，例 `x:Root.plant::x[0]`）。
category 取 x、xd、y、u、p、effect，分别表示状态、离散状态、输出、输入、参数与效果输出；batch、step、time 是系统列，不属于变量。
name 通常取 VariableInfo.name（重名时带点号 owner 前缀），effect 类别取 info.path；索引按形状展开：标量无索引，一维 `[i]`，二维 `[i,j]`，高维拉平为 `[i]`。
解析规则是 `^([^:]+):(.+?)(?:\[([^\[\]]*)\])?$`，即冒号分隔类别与名字，方括号内为分量索引。
