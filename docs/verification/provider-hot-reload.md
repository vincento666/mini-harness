# provider-hot-reload：provider 记录改动在下一轮生效（诊断与验收）

分支 `change/vision-wire-diagnose`，基线 `integration/nightly-2026-12-18@24db8fe`。

## 结论

**不是 wire 丢图。** `vision` 的落盘、`session/start.payload.vision`、`model/request.vision`
与 OpenAI 兼容请求体在「创建时就是 true」这条链路上逐段正确（下面有原文）。真正缺的是
**配置热更新**：provider 记录的改动（`vision` / `model` / `base_url` / `token` / `proxy`）
只影响**之后新建**的会话；已存在的会话一直用它创建时的快照，直到重开。

用户看到的「勾了视觉、图片没到端点」有两条触发路径，都归到这个根因：

1. 先在设置里勾选/改记录，再回到**已经开着**的会话发图；
2. 新建会话后从模型下拉切到另一条 provider 记录：`providerOptions` 不带 `vision`，
   宿主按「沿用会话当前值」处理，图片被换成占位行。

模型本身没有问题：OpenRouter `GET /api/v1/models` 的 `architecture.input_modalities`
对 `qwen/qwen4-35b-a3b` 返回 `["text","image","video"]`（2026-12-18 实测）。

## 取证：录制器 wire 前后对照

本机 OpenAI 兼容录制器记录**请求体原文**（70 字节 PNG，base64 未截断）。同一条会话、
同一条附件，中间只改一次 provider 记录的 `vision`，不重开会话。

改之前（`model/request.vision = true`）：

```json
{"role": "user", "content": [
  {"type": "text", "text": "看图"},
  {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="}}
]}
```

改之后（`model/request.vision = false`）：

```json
{"role": "user", "content": "再看\n\n[附件 shot.png（image/png, 70 字节）：当前模型未开启视觉，未发送]"}
```

日志原文（同一条会话）：

```text
session/start:   {"provider": "openai", "model": "qwen/qwen4-35b-a3b", "base_url": "http://127.0.0.1:8788/v1", "api_key_env": "MINIHNS_PROVIDER_TOKEN", "vision": true}
model/request:   {"step_id": "t1", "provider": "openai", "model": "qwen/qwen4-35b-a3b", "base_url": "http://127.0.0.1:8788/v1", "api_key_env": "MINIHNS_PROVIDER_TOKEN", "window": 128000, "reserve": 8192, "vision": true}
model/request:   {"step_id": "t2", "provider": "openai", "model": "qwen/qwen4-35b-a3b", "base_url": "http://127.0.0.1:8788/v1", "api_key_env": "MINIHNS_PROVIDER_TOKEN", "window": 128000, "reserve": 8192, "vision": false}
```

`session/start.payload.vision` 保持 `true`：它是创建时快照，规格要求不改写；
改动只体现在**下一轮**的 `model/request`。

## 形状 / 机制 / 语义

- **形状**：`HotProviderConfig`（`provider` / `base_url` / `model` / `proxy` / `token` /
  `vision`）只活在宿主进程；`HostSession.provider_id` / `provider_snapshot` 记会话与记录的
  关联，都不进日志、不进视图、不进 `session/start`。
- **机制**：`_begin_turn` 先调宿主注入的 `reload_provider()`，读 provider 仓库比对快照，
  变了就用与 `POST /model` 同一个 `build_provider` 建 `PendingSelection`，再由
  `_apply_pending` 在 `create_task` 之前装上。改配置**不写任何 durable 事件**，协议仍为 `1`。
- **语义**：记录没变什么都不做；记录坏了（base_url / 密钥校验失败）保留上一轮选择、不打断
  会话；显式 `/model` 换到别的 provider 或端点即脱离记录（之后记录改动不覆盖这次选择）；
  跨重启重装配按 `provider` + `base_url` + `model` 唯一匹配一次，匹配不唯一就不认领。

同时补上的两处（同一个解析路径上的缺口）：

- `POST /model` 对 provider 引用型会话此前**一律 400**（`环境变量
  MINIHNS_PROVIDER_TOKEN 未设置或为空`）：token 只在创建时的那份 environ 里，切换时用的是
  宿主进程环境。现在按端点回查仓库补 token；跨重启 `resume` 同理。
- 壳的视觉门禁按端点（`base_url` + `model`）优先对齐 provider 记录，并在**发送前**拦住
  「草稿里有图片、下一轮视觉是关的」：禁用发送并给 `composer-attachment-hint`，不再让图片
  静默变成占位行；模型下拉切换时请求体带 `vision`。

## 判据（新增）

`tests/test_cli_host_provider_reload.py`（seam ⑥，真实 host 子进程 + 本机 OpenAI 兼容桩）：

- 改 `vision` → 下一轮 wire 从 `image_url` 变占位行；`model/request.vision` 为 `[true, false]`；
  编辑前后日志逐条相同（不写事件）；`session/start.payload.vision` 不变。
- 轮进行中改记录：该轮请求仍是 `image_url`、`model/request.vision` 仍为 `true`；下一轮才降级。
- 改 `model` + `token`：下一轮请求体 `model` 与 `Authorization` 同步换新。
- provider 引用型会话的 `POST /model {"vision": true}` 返回 200 且下一轮图片进 wire。

`shell/tests/core/model-menu.test.ts`：`providerOptions` 带 `vision`（宿主值优先、预设默认兜底）。
`shell/tests/components/Composer.test.tsx`：图片已在草稿里而记录关掉视觉 → `composer-attachment-hint`
可见、发送按钮禁用、不发 `POST /messages`。

## 门禁

- 内核：`ruff format --diff`（176 文件已格式化）/ `ruff check`（全过）/ `mypy --strict`（67 文件）全绿；
  `pytest` 全量 `1616 passed, 29 skipped`；`coverage report --fail-under=94` → `TOTAL 94.44%`。
- 壳：`tsc --noEmit`、`vitest`（87 文件 / 721 用例）、`vite build` 全绿。
- 未改 UI 文案（发送拦截复用既有 `VISION_REQUIRED` 文案），因此没有 1440/720 截图。

## 与 dsh / 主流 harness 的偏离

- DSH 与主流 harness 把 provider 配置当作会话创建时的装配输入；改变配置要么新开会话，要么
  走显式的模型切换接口。本实现把「记录 → 会话」做成**轮边界对齐**：比 DSH 多了一条隐式
  生效路径，代价是会话选择不再完全可复现——只能靠每轮 `model/request` 的 payload 追溯。
  简化点：不做版本号 / ETag，只做「上次装上的快照 vs 当前记录」的比较。
- `token` 热更新比 DSH 更激进：DSH 的凭据是进程级环境变量，换密钥要重启；这里会话下一轮
  就换。好处是不用重启，代价是「轮中途换密钥」不生效且用户看不到任何提示（只在下一轮生效）。

## 坏味道

- `HostSession` 上挂了 `provider_id` / `provider_snapshot` / `reload_provider` 三个宿主层概念，
  会话层被动知道「provider 记录」；更干净的做法是把它们收进一个 `ProviderBinding` 值对象。
- `provider_id` 不进日志，跨重启只能按端点三件套猜一次；同一端点有多条记录时直接放弃认领
  （静默不热更新）。要根治得在 `session/start.payload` 加 `provider_id`，那是一次 payload
  契约变更，本 change 没做。
- `apply_provider_config` 的「记录没变」判定依赖快照相等，`/model` 只改 `vision` 时快照不更新，
  之后记录再改一次才会覆盖——语义上可接受，但读代码时容易误会。
- 壳仍然不渲染 `user/message.payload.attachments` 的历史标签（既有缺口），所以「上一轮图片
  被降级」在气泡上没有标记，只能靠下一次发送时的 hint 与日志发现。

## 已知缺口

- 跨重启后同一端点存在多条 provider 记录时会话不认领热更新（宁可不做，不猜）。
- `docs/verification` 之外的 OpenSpec delta 未写：本 change 目前只有实现与判据，没有
  `openspec/changes/provider-hot-reload/` 的 proposal / spec 差量，归档前需补。
