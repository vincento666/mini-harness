# mem2-memory-wiki — UAT 场次手册（apply 完成，待跑）

**状态**：**apply 完成（2026-11-30），观察表待人跑后填写**。判的是「记忆装不下之后的手感」：
按索引找得到、跨 topic 搜得到、lint 看得见、旧文件拆得回。

**关键场次**：涉及迁移（场 5）与索引/文件结构（场 1–3）的读数必须人跑；其余非手感场次可人裁代跑。
本 change 不涉及发布、合并或外部副作用。

## 跑之前的准备

- 端点：真实端点验收单独记录在 `docs/verification/mem2-memory-wiki-real-endpoint.md`；本 UAT 用
  `--provider mock` 固定 fixture，只判机制与观察读数。
- 每个场次独立 `--session-dir` 与 `--workspace`，互不污染。
- 索引 fixture：`MEMORY.md` 首行 `<!-- mini-memory-index v1 -->`，两个 topic：
  `topics/package-manager.md`（含 `pnpm`）、`topics/testing.md`（含 `pytest`）。
- 扁平 fixture：一份无 marker 的 `MEMORY.md`，含 `# 标题`、前言、`## A` / `## B` 两节。

## 场次

| # | 跑法 | 判据 |
|---|---|---|
| 1 | 索引 fixture 启动一轮（只读） | `memory/loaded.kind=index`；content 含索引、topic 清单、`Memory dir`，不含 topic 正文 |
| 2 | 用注入的 `Memory dir`，以 `read` 读 `topics/package-manager.md`；再用 `memory(action="read", topic=…)` 读同一 topic | 两条路径都返回 `pnpm`；文件名/行号一致；读不触发围栏 |
| 3 | `memory(action="search", query="pnpm")` | 命中 topic 正文，结果带 `topic:` 前缀；索引命中带 `index:`；≤4096 字节 |
| 4 | 制造一个孤儿（`topics/orphan.md` 不进索引）与一个死链（索引指向不存在的文件） | `minihns memory lint` 同时报 orphan 与 dead link，退出码 1；文件字节不变 |
| 5 | 对扁平 fixture 跑 `memory split --scope project --dry-run`，再跑 `--write` | dry-run 打印 `general` + 两节；`--write` 后按索引拼回与原文逐字节相等；`MEMORY.md` 原有内容不丢 |

逐场命令（fixture 落在仓库根的 `.tmp/uat-mem2/`，可随时删掉重建）：

```bash
# 准备索引 fixture 与扁平 fixture
mkdir -p .tmp/uat-mem2/project/.minihns/memory/topics
printf '<!-- mini-memory-index v1 -->\n- [包管理器](topics/package-manager.md) — pnpm\n- [测试](topics/testing.md) — pytest\n' > .tmp/uat-mem2/project/MEMORY.md
printf -- '- 包管理器是 pnpm；锁文件叫 pnpm-lock.yaml\n' > .tmp/uat-mem2/project/.minihns/memory/topics/package-manager.md
printf -- '- 测试用 pytest\n' > .tmp/uat-mem2/project/.minihns/memory/topics/testing.md

# 场 1–3：cd .tmp/uat-mem2/project 后启动一轮（--provider mock --session-dir ../s1），
# 从日志看 memory/loaded；再手动调用 read(topic) 与 search(pnpm)
# 场 4：在 .tmp/uat-mem2/project 下制造孤儿与死链后运行
#   /Users/vincento/work/develop/mini-harness/.venv/bin/minihns memory lint --scope project
# 场 5：准备扁平 fixture 后运行
#   /Users/vincento/work/develop/mini-harness/.venv/bin/minihns memory split --scope project --dry-run
#   /Users/vincento/work/develop/mini-harness/.venv/bin/minihns memory split --scope project --write
```

## 观察记录

| # | 日期 | 执行人 | session / 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |

## 已知边界

- 本 UAT 不验真实模型的选择行为；「模型会不会按索引读」由真实端点场次判。
- `bash` 可绕过 `memory` 的 CAS（ADR-0047）；本手册不把它当通过条件，只在观察到漂移时记录。
- 索引超限、7 类 lint finding、split 冲突等边界由单元测试覆盖，UAT 只抽代表场次。
