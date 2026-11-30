# mem2-memory-wiki — UAT 代跑结果的独立复核

**复核日期**：2026-11-30
**复核角色**：独立子代理（与执行方不同上下文、不同角色）。执行方提供的观察表读数只当**待验命题**，
本复核一律从会话日志与磁盘产物重新取值，能安全重跑的只读场次（4、5）现场重跑。
**分支**：`change/mem2-memory-wiki`；复核前后 `git status --short` 均为仅
`M docs/verification/mem2-memory-wiki-uat.md`，未发现源码或其它文档被改动（`.tmp/` 被 `.gitignore:24` 忽略）。
**证据根**：`.tmp/uat-mem2/`（执行方产物，未修改）；独立重跑副本 `.tmp/uat-mem2-review/`。

## 复核方法

- 用 `python3` 逐行解析三份 JSONL，直接打印 `memory/loaded` 的 `kind/bytes/truncated/topics/content`、
  `tool/call` 与 `tool/result` 的 `outcome/content`，并对关键子串做包含性判断。
- 场 4：在原 `project4/` 上重跑 `minihns memory lint --scope project`（lint 只读），记录退出码、
  stdout/stderr，并在重跑前后各取一次 `shasum -a 256` 与 `wc -c`。
- 场 5：先按索引顺序把 topic 正文拼回与原文做逐字节比对；再把 `flat-original.md` 复制成一份全新的
  无 marker `MEMORY.md`，在 `.tmp/uat-mem2-review/flat/` 独立重跑 `--dry-run`（验证不写盘）与
  `--write`（验证无损与索引形状）。

## 逐场判定

| # | 判据 | 一手证据 | 判定 |
|---|---|---|---|
| 1 | `memory/loaded.kind=index`；content 含索引、topic 清单、`Memory dir`；不含 topic 正文 | `s1/058fdf7f99d3459c96f20ea82b684170.jsonl` 中唯一一条 `memory/loaded`：`kind=index`、`bytes=124`、`truncated=false`、`path=MEMORY.md`、`topics=[package-manager 53B, testing 19B]`（与 `MEMORY.md` 实测 124 B 一致）。content 实测含 `# 项目记忆索引（124 字节 / 上限 4096 字节、32 条）`、两行 `- [..](topics/..md) — ..`、`Topics (2): package-manager.md 53 B (2026-11-30); testing.md 19 B (2026-11-30)`、`Memory dir: /…/.tmp/uat-mem2/project/.minihns/memory`；经判断 `'锁文件' in content -> False`、`'测试用 pytest' in content -> False`。注入块除 `Memory dir` 外无其它绝对路径；`session/start.sandbox=read-only`，全会话仅 1 条 `memory/loaded` | PASS |
| 2 | `read` 读 `topics/package-manager.md` 与 `memory(action=read, topic=package-manager)` 都 OK 且含 `pnpm`；无围栏拒绝 | `s2/657363756c7e4302bd96440fe0dfc767.jsonl`：`tool/call c1 name=read args.file_path=…/topics/package-manager.md`，`tool/result outcome=OK content="1: - 包管理器是 pnpm；锁文件叫 pnpm-lock.yaml"`；`tool/call c2 name=memory args={action:read, scope:project, topic:package-manager}`，`tool/result outcome=OK content="- 包管理器是 pnpm；锁文件叫 pnpm-lock.yaml\n"`。均含 `pnpm`，内容与磁盘 `package-manager.md`（53 B）一致（前者带 `行号:` 前缀、后者为裸正文，属两种入口的既定差异）。事件类型统计中无 `error` / `fence` / `approval/request` / `approval/response` | PASS |
| 3 | `memory(action=search, query=pnpm)`：结果含 `topic:` 前缀、索引命中含 `index:`、≤4096 字节 | `s3/c01e533d75a649409fc2e10ee649cabd.jsonl`：`tool/call` 为 `memory {action:search, scope:project, query:pnpm}`，`tool/result outcome=OK`，content=`index:2: - [包管理器](topics/package-manager.md) — pnpm\ntopic:package-manager:1: - 包管理器是 pnpm；锁文件叫 pnpm-lock.yaml`。实测 UTF-8 **139 字节**（≤4096），同时含 `index:`（索引命中，行号 2）与 `topic:package-manager:`（topic 命中，行号 1） | PASS |
| 4 | `minihns memory lint --scope project` 退出码 1、同时报 orphan 与 dead link；文件字节不变 | 在 `project4/` 现场重跑：退出码 **1**；stdout 两行 `project: 索引指向不存在的 topic：topics/missing.md`（死链）、`project: 未进索引的 topic：orphan.md`（孤儿）；stderr 空。重跑前后 sha256 完全一致：`MEMORY.md cac73c74…`、`orphan.md b5f78506…`、`package-manager.md a93d7419…`、`testing.md 02d319e8…`；字节 `165 / 36 / 53 / 19 = 273` 前后不变 | PASS |
| 5 | dry-run 打印 `general` 与两节且不写盘；`--write` 后按索引顺序拼回与原文逐字节相等；`MEMORY.md` 变 marker 开头的索引 | ① 执行方 `flat/` 产物：`general.md 125 B + a.md 82 B + b.md 85 B` 按索引顺序拼接 = **292 B**，与 `flat-original.md`（292 B）**逐字节相等**，sha256 同为 `90255f06…`；`flat/MEMORY.md` 142 B，首行 `<!-- mini-memory-index v1 -->`。② 独立重跑（新副本，无 marker 的 `MEMORY.md` 即原文）：dry-run 退出码 0，输出 `general → general (125 字节)`、`## A → a (82 字节)`、`## B → b (85 字节)`、`dry-run：未写盘…共 3 个 topic`；重跑后目录仍只有 `MEMORY.md`，sha256 `90255f06…` 未变（证明 dry-run 不写盘）；随后 `--write` 退出码 0，`MEMORY.md` 首行变为 marker，索引顺序 `general,a,b`，拼回 292 B 与原文逐字节相等 | PASS |

## 总体结论

**五场全部 PASS。** 无 FAIL，无证据缺口。

- 场 1：索引注入形状与「不注入正文」成立，`bytes=124` 与磁盘一致。
- 场 2：两条读入口都返回正文且含 `pnpm`，只读场景无围栏/审批事件。
- 场 3：跨索引 + topic 搜索成立，前缀与 139 字节上限读数可复现。
- 场 4：lint 现场重跑退出码 1、同时报死链与孤儿，且四个文件 sha256/字节不变。
- 场 5：dry-run 不写盘、`--write` 后拼回逐字节等于原文、索引带 marker，独立副本复现一致。

## 与执行方读数的一致性

与执行方观察表**无实质不一致**。逐项对照：场 1 的 `kind/bytes/topics/`不含正文、场 2 两条 `content`、
场 3 的 139 字节与两处前缀、场 4 的 165/36/53/19 与退出码 1、场 5 的 125/82/85→292 与 marker，
均复核一致。

一处需说明的口径差异（非读数矛盾）：场 2 中 `read` 工具结果为带 `1:` 行号前缀的单行，而
`memory(action=read)` 为裸正文并以换行结尾；手册所述「文件名/行号一致」按「同一 topic、同一内容」
理解，两入口指向同一文件且正文一致，不影响判定。场 5 的「dry-run 当时未写盘」无法从已被 `--write`
覆盖的 `flat/` 目录回溯，故以独立副本重跑取证。
