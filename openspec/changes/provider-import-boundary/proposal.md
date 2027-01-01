# provider-import-boundary：proposal

> 基线：`main@17a81158`。现状证据：`scripts/check-import-boundaries.py` 在 main 上实跑退出码 1，
> 报 `provider -> attachments（provider 只允许 contracts, events）：
> src/mini_harness/provider/openai_compat.py`。这是 origin/main 的既有欠账，本轮任何分支都没碰它，
> 因此它让每个 change 的归档门禁都红同一条。

## 为什么

`scripts/check-import-boundaries.py` 的规则是：events / provider / context 只能依赖 events 与 contracts。
provider 越界 import `mini_harness.attachments` 有两处实质耦合：

1. **存储布局**：provider 通过 `read_from_root` 知道了「附件根目录 + `<2hex>/<64hex>` 内容寻址路径 +
   id 形状校验」这套 R6 规则。存储归 `attachments` 所有，provider 只是读方。
2. **provider 自己的规格值**：`TEXT_INLINE_MAX_BYTES` / `TEXT_INLINE_TOTAL_MAX_BYTES` 与 `is_image`
   定义在 `attachments` 里，但注释本来就写着「provider 规格」，且全仓只有 provider 用它们。

欠账不修，每个 change 的 `scripts/check-change.sh` 都红一条，门禁读数失去意义。

## 做什么

1. **依赖倒置**：`OpenAICompatProvider` 不再收 `attachment_root: Path | None`，改收
   `read_attachment: Callable[[str], bytes | None] | None`——「按附件 id 读字节」的能力由调用方注入。
   provider 不再推导路径、不再校验 id 形状。未注入时按「字节不可读」处理（与今天 `root=None` 相同）。
2. **规格值归位**：两个内联上限与 `is_image` 迁进 `provider/openai_compat.py`（值逐字节不变：
   32 KiB / 64 KiB / `mime.startswith("image/")`），从 `attachments` 删除——它们在 `attachments` 里已无使用者，
   留着就是两份真源。
3. **装配层接线**：`session/assembly.build_provider` 仍收 `attachment_root: Path | None`（宿主四个调用点不变），
   在这一层把它转成 `partial(read_from_root, attachment_root)` 注入 provider。存储知识留在 session 层。
4. **钉边界**：新增 `tests/test_provider_import_boundary.py`——AST 扫 provider 包，MUST NOT import
   `attachments`、只允许 events / contracts / provider 自身；另跑一次门禁脚本在合成树上仍能拦下回潮。

## 不做什么

- 不改 `scripts/check-import-boundaries.py` 的规则、也不改 `LOW_LAYERS` 白名单——变绿靠修导入本身。
- 不改 provider 的对外行为：请求体形状、占位文案、data URL 缓存键、降级重发一次、文本内联上限全部逐点不变。
- 不改 `generate(messages, tools, signal, on_delta, on_reasoning, on_tool_delta)` 契约，不改 spec 里
  已定的 provider 协议面；只换 `OpenAICompatProvider.__init__` 的一个构造入参名与类型。
- 不改 `attachments.py` 的存储实现、路径派生与 `read_from_root` 本身（它仍被装配层与
  `tests/test_attachments.py` 使用）。
- 不动 `session/host.py` 的四个 `attachment_root=state.attachments.root` 调用点。
- 不 push、不开 PR、不合 main；不碰 #291 分支与其它工作树。

## DSH 对照

本 change 不新增运行时机制，无 DSH 对应物，也不声称对齐：这是 mini 自有的分层卫生问题
（`scripts/check-import-boundaries.py` 是 mini 自己的门禁）。唯一与 DSH 语义相关的是「provider 只认
能力、不认存储布局」这条：注入读取函数后 provider 的可测面与 DSH 的 provider 适配器同样只依赖
请求/响应形状，存储归调用方。

## 风险与代价

- 构造入参由 `attachment_root` 换成 `read_attachment`：`OpenAICompatProvider` 的构造面是跨模块接口
  （`session/assembly.py` 与 `tests/test_provider_openai.py` 共 10 处）。改名不保留兼容别名——旧名在本仓
  内的引用一次性改完，留别名只会让边界重新变模糊。
- `attachments` 少了三个公开名字（两个常量 + `is_image`）：全仓 grep 确认只有 provider 用，无壳/文档/脚本引用。
- 变异面：把注入的读取能力改回「provider 自己拼路径」即可复现越界——由新判据与门禁脚本双保险拦住。

## 验收

判据与实测输出记在本 change 的 `tasks.md`（修前/修后门禁原文、相关测试与全量门禁读数、
`openspec validate provider-import-boundary --strict`）。收尾四项（真实端点验收 / UAT / 变异 / Learning Gate）
按 `openspec/config.yaml` 的规矩在归档前做，本 change 只登记不代做。
