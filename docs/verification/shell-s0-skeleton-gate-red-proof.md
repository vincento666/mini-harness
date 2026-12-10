# shell-s0-skeleton — 边界扫描红证

**日期**：2026-12-10。执行器：`scripts/shell-gates.sh`（规则出处：`shell/ARCHITECTURE.md`）。

## 方法

分别向 `shell/src/{core,runtime,components,stores}/__probe.ts` 写入一条违规样例，运行 `scripts/shell-gates.sh` 断言退出码非零；删除样例后断言回到 0。

## 结果

| 违规样例 | 命中的规则 | 退出码 | 删除后 |
|---|---|---|---|
| `core`: `import { useState } from "react"` | core 禁止 UI 框架 import | 1 | 0 |
| `runtime`: `import { create } from "zustand"` | runtime 禁止 UI 框架 import | 1 | 0 |
| `components`: `fetch("/api/health")` | components 禁止 fetch/EventSource/定时器 | 1 | 0 |
| `components`: `import { reduce } from "../core/reduce"` | components 禁止越层 import | 1 | 0 |
| `stores`: `setTimeout(...)` | stores 禁止 fetch/EventSource/定时器/localStorage | 1 | 0 |
| `components`: `dangerouslySetInnerHTML` | 禁止 dangerouslySetInnerHTML/innerHTML | 1 | 0 |
| `runtime`: 字符串含 `127.0.0.1:19410` | 禁止硬编码端口 19410/19420 | 1 | 0 |

基线（`shell/src` 无违规文件）与每次删除样例后均为 `exit 0`、输出 `shell-gates: 边界扫描通过`。
