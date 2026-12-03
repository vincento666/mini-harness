# Design: E2 组件接缝（首批）

## 1. 形状（数据与接口）

```python
# src/mini_harness/components.py
@dataclass(frozen=True)
class ComponentInfo:
    id: str            # "context/default"、"provider/openrouter"、"approval/auto"
    version: str       # "1.0.0"
    config_hash: str   # sha256(canonical_json(config))[:12]

class ContextPolicy(Protocol):
    info: ComponentInfo
    def assemble(self, events: Sequence[EventRecord]) -> AssembledContext: ...
    def should_compact(
        self, events: Sequence[EventRecord], messages: Sequence[Message], settings: SessionSettings
    ) -> bool: ...

class CompactionPolicy(Protocol):
    info: ComponentInfo
    def shadowed_range(
        self, events: Sequence[EventRecord], settings: SessionSettings
    ) -> dict[str, int] | None: ...
    def summary_messages(
        self,
        events: Sequence[EventRecord],
        context: AssembledContext,
        rng: dict[str, int],
        settings: SessionSettings,
    ) -> list[Message] | None: ...
    def tokens_after(
        self, events: Sequence[EventRecord], rng: dict[str, int], summary: str
    ) -> int: ...

class FailurePolicy(Protocol):
    info: ComponentInfo
    def is_overflow(self, failure: ProviderFailure) -> bool: ...

@dataclass(frozen=True)
class SessionComponents:
    provider: ComponentInfo
    approval: ComponentInfo
    context: ContextPolicy
    compaction: CompactionPolicy
    failure: FailurePolicy
    def payload(self) -> list[dict[str, str]]: ...  # 固定顺序 provider/approval/context/compaction/failure
```

## 2. 机制（谁在何时做什么）

- **组合在会话开始前**：`session/assembly.py::assemble` 在 `EventLog.start` 之前调用
  `compose_components(settings, approval_id=...)`；`Prepared.components` 随装配结果返回。
- **入口传参**：`turn_loop.run_session`（run / serve）、`cli/main.py::_chat_session`、`session/host.py` 的 `SessionEnv` 构造与 `replace`、`tools/subagent.py` 的子会话都显式传 `components`；子会话**继承父会话** `session.components`，保证同一会话树用同一套策略。`approval` 清单按实际门记：CLI 用 `settings.approval`，host 记 `host`，子会话记 `unavailable`。
- **轮循环只经接口调用（四处装配点全部改）**：
  - 首装配 `context = env.components.context.assemble(events)` 取代 `fold(events)`（`turn_loop.py:1486`）；
  - 压缩后再折 `context/assembled` 之前同样走 `assemble`（`turn_loop.py:1506`）；
  - 溢出重试重折 `fold(reread)` 走 `assemble`（`turn_loop.py:954`）；
  - `tokens_after` 里的 `fold(surviving)` 收进 `CompactionPolicy.tokens_after`（`turn_loop.py:1061`）。
  - 触发判定 `env.components.context.should_compact(...)` 保持现有 `预算读数 > 触发线`；
  - `env.components.compaction.shadowed_range/summary_messages/tokens_after` 取代 `_shadowed_range` 与摘要请求的内联逻辑；
  - `env.components.failure.is_overflow(failure)` 决定是否走请求级压缩重试；停止理由仍是原有常量，组件不能改词表。
- **记录**：`start_session` 在 `session/start.payload` 里新增
  `"components": env.components.payload()`；不写路径、不写密钥、不写绝对地址。
- **会话隔离**：组合对象冻结在 `SessionEnv`；同进程开会话时各自组合，互不读写全局单例。

## 3. 语义（默认值、边界、错误）

- 默认实现必须是**纯委托**：`DEFAULT_CONTEXT_POLICY.assemble` 就是 `fold`，
  `DEFAULT_COMPACTION_POLICY` 就是现有 `_shadowed_range` / 摘要裁剪 / `tokens_after` 公式，
  `DEFAULT_FAILURE_POLICY.is_overflow` 只认 `PROVIDER_CONTEXT_OVERFLOW`。默认路径的日志、停止理由、事件顺序逐点不变。
- `summary_messages` 复现现有「头部 + 区间折出 + 指令，装不下就从头部按往返整对丢」；返回 `None` 等价于「没有可发的摘要请求」，调用方按现有 `None` 路径走向溢出。
- `config_hash` 只哈希组件配置（默认 `{}`），不哈希运行期输入；跨机器稳定。
- 组件在边界内抛异常属于内核故障，沿用现有 `InternalFailure` 路径，不新增结果词。
- **replay 的边界**：replay 只读日志、不实例化组件，所以同一份日志的 replay 结果与组件无关；非默认组件会产生不同的日志前缀，跨前缀不可比。跨版本重跑比较 deferred 到 R3（replay 不重放策略调用）；`resume` 也不校验历史清单，只继续写同一会话。
- **装配点边界**：`cli/host.py` 的 snapshot / 事件投影直接读 `fold`，它是读侧投影、不是轮循环装配，本轮不改；只有 `turn_loop.py` 的四处装配点走 `ContextPolicy`。
- **不做**：运行中替换、文件 watch、组件目录发现、CLI `--component`、依赖图与版本求解。

## 4. 与 DSH 的对应（一手）

| 本设计 | DSH 一手 | 关系 |
|---|---|---|
| `SessionComponents` + 会话前组合 | `packages/bundle/base`：组合是 bundle/profile，`packages/core` 只留可换主干 | aligned（组合与主干分开） |
| `CompactionPolicy` 契约与默认实现分离 | capability-seams 三角色；`packages/compaction` 共享契约 + 多 provider | aligned（契约/实现分离），simplified（本轮只有一个默认 provider 与一个触发点） |
| `ContextPolicy` 装配替换 | `packages/context` 注入 user-role 上下文，不是改 fold | **simplified**：同名不同机制；mini 的装配是投影，替换后只影响本会话日志，不是 DSH 的 durable context 插件 |
| 不做 Cordis 服务图 / fiber / HMR | `packages/core` 的 ctx 服务、bundle patch | simplified（ADR-0035 既定窄化；代价：无热插拔/远程组件） |
| 只记录 `config_hash`，不记录路径 | 无直接对应（DSH 用包名+profile） | simplified（本地可信组件，R3 归因够用） |

## 5. 风险与对策

- **伪替换**：fake 只从 `SessionEnv.components` 注入；判据断言 `model/request` / `step/end` / `compaction/summary` 的可观察差异；`turn_loop.py` 的 diff 不得出现 fake 名称。
- **抽象泄漏**：默认策略是纯委托；不允许 fake 需要改 `SessionEnv` 之外的构造路径。
- **范围蔓延**：只抽三个策略 + 两个已有 Protocol 的清单；其余组件在 proposal 的 Non-goals 里。
