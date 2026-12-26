# team-write-scope-lease：proposal

> 需求来源：BL-01「写作用域租约」（`exp-bottom-layer-backlog.md`，本沙箱未取到原文，口径按任务书 5 条）。触发依据：`docs/adr/0048-memory-thin-tool-no-cas.md` 的触发条件「若出现并发写者或多 agent 同写，重新评估文件锁或 CAS」——agent team 的并行子成员正是当初写下的那个条件。
> 基线：任务书写 `exp/agent-team-0.1.5@7df16aa`；本沙箱只有 `main@dd45448`（该提交不在本地与 `origin`），见「基线与偏差」。

## 基线与偏差

- `7df16aa` 在本沙箱与 `origin` 都不存在（`git cat-file` 报 Not a valid object name）；`git fetch origin` 后仍只有 `main`。本 change 的文档落在 `main@dd45448` 的 `change/team-write-scope-lease` 分支上。
- 因此 design 的接线点同时给「文件:行」与「符号名」：行号以 `main@dd45448` 为准，apply 前在 exp 基线上按符号重锚一次（`docs/CURRENT.md` 的口径：与仓库实况不符时以实况为准并报偏差）。
- `exp-bottom-layer-backlog.md` 在本沙箱不存在，BL-01 的判据取自任务书原文；BL-04 的原文同样缺失，依赖结论见 §依赖。

## 做什么

给「会改动且有目标路径」的工具加一层**文件级写作用域租约**：同一路径同一时刻只允许一个成员处于「已获准写、尚未写完」的状态，第二个成员要么等到它写完，要么以既有结果词 `DENIED_BY_FENCE` 失败。

1. **获取**：`dispatch` 在围栏与 approval 都通过之后、执行之前获取；键复用既有规范化路径键 `path_key`（realpath + 大小写折叠），因此 `a.md`、`./a.md`、`sub/../a.md` 与符号链接指向同一文件时是同一把锁。
2. **释放**：这次调用结束即释放（正常返回、结果词失败、异常、取消都在 `finally` 里）。
3. **冲突**：有界等待（`LEASE_WAIT_SECONDS`，默认 5 s）；超时后产出 `tool/result(outcome: DENIED_BY_FENCE)`，**不写** `error/fence`、**不终止**回合、退出码不受影响——成员可以换文件或稍后重试，而不是整轮被打死。
4. **父子规则**：同一会话树共用一张租约表；祖先请求被后代持有时**抢占**（后代后续写同一路径得到 `DENIED_BY_FENCE`），后代请求被祖先持有时**不抢占**、只等待；兄弟与不同树之间只有等待。租约只加互斥，**不授予也不收回**写权限（档位与边界仍是唯一权限来源）。
5. **失效**：进程内易失、不落盘（照 `goal_runtime` 的既有先例）；持有上限 `LEASE_HOLD_SECONDS`（默认 60 s）只做兜底，正常路径永不触发。

## 不做什么

- **不做 UI**：没有任何界面、状态或提示变化；host 协议 `protocol` 仍为 `1`。
- **不做跨机协调**：不跨进程、不跨机器；表随进程消失，不做文件锁、不做 OS 级强制。
- **不做细粒度段落锁**：不做行/段落/hunk 级租约，不做「读锁/写锁」两态，不做优先级队列。
- **不改事件 schema**：不新增事件类型、不改 payload 字段、不新增 tool 结果词、不扩 `error/fence.code` 词表、不新增工具。
- **不覆盖** `bash`（无目标路径，无法枚举）、记忆存储工具（ADR-0048 的「最后写入者胜」不动）、以及跨调用的「读后写」丢失更新（那是写前必读与 CAS 的域）。
- 不改 A–F 六条不变量中的任何一条。

## DSH 对照

- **DSH 这么做**：`dsh-fs-local` 在 Windows 侧绑定 `LockFileEx` / `UnlockFileEx` 做文件锁，并与受限令牌、Job Object 同一批 `advapi32`/`kernel32` 绑定（证据：`docs/dsh-reference/DSH逆向分析报告.md` §8.1 的绑定表，属二手索引，未做视觉/一手复核）。
- **mini 版故意简化**：不在 OS 层加锁，改为进程内协调。理由与既有边界一致——「围栏不做 OS 级强制」（`openspec/specs/fences/spec.md`「围栏不做 OS 级强制」），且 OS 锁的语义（锁粒度、崩溃释放、跨平台差异）会把 MVP 拉进平台矩阵。代价写进 `docs/adr/0076-write-scope-lease-in-process.md`。
- **成员级写作用域**：本沙箱没有可指到赋值点的 DSH 一手资料，**既不宣称 DSH 有、也不宣称没有**；本 change 记为 mini 新增，对齐复核时查到一手赋值点再改判。

## 依赖

- **BL-04 不必先做**：BL-01 只需要两个既有事实——会话身份（`SessionEnv.log.session_id` 与 `SessionSettings.parent_session_id`，深度上限 `MAX_DEPTH = 1`）与派发时点（`dispatch_tool_call` 的执行段）。二者与 BL-04 的产物无关；即使 BL-04 改成员记录或消息路由，也不改变「谁在写哪个文件」的判定输入。
- 唯一需要核对的是 BL-04 原文是否**反向声明**了「BL-01 依赖 BL-04」；本沙箱缺该文件，列为 propose 人审第一项。**apply 重核（2026-12-21）**：本沙箱与共享盘仍无 `exp-bottom-layer-backlog.md`，无法取证；结论保持不变并标注「未取证」，不改判。

## 风险与代价

- 5 s 有界等待会让同路径并发的成员变慢（上限即一次等待）；不改就只能是「立即失败」，那会让并行成员频繁空转。
- 复用 `DENIED_BY_FENCE` 带来语义分叉（同一个词有两种收尾），必须靠 ADR-0076 与 fences delta 写死差异，否则下一个 agent 会把它「统一」掉。
- `bash` 缺口：`bash` 写同一文件不受租约约束，两条路径混用时仍可能丢失更新（已知、非目标、写进 design 的缺口清单）。

## 规模

估算 8 个文件、约 290 改动行（含测试），在单 PR ≤ 400 行 / ≤ 20 文件之内，不拆段；切段方案见 design §8。
