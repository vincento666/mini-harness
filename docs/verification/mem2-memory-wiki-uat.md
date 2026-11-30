# mem2-memory-wiki — UAT 场次手册（代跑 + 独立复核通过）

**状态**：**五场已代跑（2026-11-30，独立子代理）并由独立上下文复核全部 PASS**
（[复核记录](mem2-memory-wiki-uat-review.md)）。判的是「记忆装不下之后的手感」：
按索引找得到、跨 topic 搜得到、lint 看得见、旧文件拆得回。

**关键场次口径（2026-11-30 人裁）**：默认由独立子代理代跑、另一独立上下文判 PASS/FAIL；
执行与审核不得同一角色。纯手感、tty 交互或缺失接缝的场次才留给人跑。本 change 不涉及发布、合并或外部副作用。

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
| 1 | 2026-11-30 | 独立子代理（代跑） | `minihns run --provider mock --fixture ../f1.json -p … --sandbox read-only --yes --workspace . --session-dir ../s1`（cwd=`project`）；session `058fdf7f99d3459c96f20ea82b684170` | `memory/loaded`：`kind=index`、`bytes=124`、`truncated=false`、topics=`package-manager(53B)`、`testing(19B)`；content 含 `# 项目记忆索引（124 字节 / 上限 4096 字节、32 条）`、两行索引、`Topics (2): package-manager.md 53 B (2026-11-30); testing.md 19 B (2026-11-30)`、`Memory dir: …/.tmp/uat-mem2/project/.minihns/memory`；不含 topic 正文（无「锁文件」、无「测试用 pytest」） | 通过（独立复核） |
| 2 | 2026-11-30 | 独立子代理（代跑） | `minihns run --provider mock --fixture ../f2.json -p … --sandbox read-only --yes --workspace . --session-dir ../s2`（cwd=`project`）；session `657363756c7e4302bd96440fe0dfc767` | 第 1 步 `read`（绝对路径 `…/topics/package-manager.md`）：`outcome=OK`，content=`1: - 包管理器是 pnpm；锁文件叫 pnpm-lock.yaml`；第 2 步 `memory(action="read", topic="package-manager")`：`outcome=OK`，content=`- 包管理器是 pnpm；锁文件叫 pnpm-lock.yaml\n`；两条都含 `pnpm`；日志无 `error/fence` / `approval/response`，未被围栏拒绝 | 通过（独立复核） |
| 3 | 2026-11-30 | 独立子代理（代跑） | `minihns run --provider mock --fixture ../f3.json -p … --sandbox read-only --yes --workspace . --session-dir ../s3`（cwd=`project`）；session `c01e533d75a649409fc2e10ee649cabd` | `memory(action="search", query="pnpm")`：`outcome=OK`，content 139 字节（≤4096）；内容=`index:2: - [包管理器](topics/package-manager.md) — pnpm` + `topic:package-manager:1: - 包管理器是 pnpm；锁文件叫 pnpm-lock.yaml`；带 `topic:` 前缀，索引命中带 `index:` | 通过（独立复核） |
| 4 | 2026-11-30 | 独立子代理（代跑） | `minihns memory lint --scope project`（cwd=`.tmp/uat-mem2/project4`，fixture 由索引 fixture 复制后加 `topics/orphan.md` 与索引死链行） | 退出码 `1`；stdout 两行：`project: 索引指向不存在的 topic：topics/missing.md`、`project: 未进索引的 topic：orphan.md`；stderr 空；字节前/后一致：`MEMORY.md` 165、`orphan.md` 36、`package-manager.md` 53、`testing.md` 19（共 273），四文件 sha256 均未变 | 通过（独立复核） |
| 5 | 2026-11-30 | 独立子代理（代跑） | `minihns memory split --scope project --dry-run`，再 `--write`（cwd=`.tmp/uat-mem2/flat`，原文另存 `../flat-original.md`） | dry-run 退出码 `0`，打印 `general → general (125 字节)`、`## A → a (82 字节)`、`## B → b (85 字节)`、`dry-run：未写盘；加 --write 执行。共 3 个 topic`；未写盘（仅 `MEMORY.md`，sha256 `90255f06…` 不变，无 `.minihns/`）；`--write` 退出码 `0`，打印 `已写入 3 个 topic 与索引（MEMORY.md）`；按索引顺序 `general,a,b` 拼回 292 B，与原文 292 B 逐字节相等；`MEMORY.md` 已变为索引（142 B，首行 marker） | 通过（独立复核） |

## 已知边界

- **判定口径**：五场由独立子代理代跑、另一独立上下文复核（2026-11-30），逐场证据见
  [复核记录](mem2-memory-wiki-uat-review.md)；日后补跑 tty 时读数追加到本表，不推翻本条。
- 本 UAT 不验真实模型的选择行为；「模型会不会按索引读」由真实端点场次判。
- `bash` 可绕过 `memory` 的 CAS（ADR-0047）；本手册不把它当通过条件，只在观察到漂移时记录。
- 索引超限、7 类 lint finding、split 冲突等边界由单元测试覆盖，UAT 只抽代表场次。
