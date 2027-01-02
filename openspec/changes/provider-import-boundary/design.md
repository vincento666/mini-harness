# provider-import-boundary：design

## 1. 插入点（基于 `17a81158` 实际代码）

| 位置 | 现状 | 本 change 的改法 |
| --- | --- | --- |
| `src/mini_harness/provider/openai_compat.py:21-26` | `from mini_harness.attachments import TEXT_INLINE_MAX_BYTES, TEXT_INLINE_TOTAL_MAX_BYTES, is_image, read_from_root` | 删除整条 import；两个常量与 `_is_image` 在本模块内定义（值不变） |
| 同文件 `:94` / `:118` / `:168` | `_data_url` / `_user_content` / `_wire_messages` 收 `attachment_root: Path \| None` | 改收 `read_attachment: AttachmentReader \| None` |
| 同文件 `:634` / `:650` | `__init__(attachment_root=...)` 存 `self._attachment_root` | 改 `read_attachment=...` 存 `self._read_attachment` |
| 同文件 `:667` / `:739` | `_body` / `with_model` 透传 `attachment_root` | 透传 `read_attachment` |
| `src/mini_harness/attachments.py:26-28, 135-136` | 定义两个内联上限与 `is_image`（本模块内无使用者） | 删除（唯一使用者是 provider） |
| `src/mini_harness/session/assembly.py:194/258/348/552` | `build_provider` / `assemble` 收 `attachment_root: Path \| None` 并直传 provider | 签名不变；在 `build_provider` 内转成 `partial(read_from_root, attachment_root)` 注入 |
| `src/mini_harness/session/host.py:1157/1836/2541/2644` | `attachment_root=state.attachments.root` | 不改 |
| `tests/test_provider_openai.py`（9 处） | `OpenAICompatProvider(..., attachment_root=<path>)` | 改 `read_attachment=_reader(<path>)`（`partial(read_from_root, root)`） |

## 2. 形状

provider 侧新增一个能力别名（与文件里既有的 `ApiKeySource = Callable[[], str | None]` 同形）：

```python
AttachmentReader = Callable[[str], bytes | None]
```

语义：`read_attachment(attachment_id)` 返回字节；读不到（不存在、id 形状不合法、IO 错）返回 `None`。
`None` 本身表示「这一轮没有读取能力」——两种情况在 provider 里同义：按「附件字节不可读」出占位行，
不抛异常、不失败整轮（不变量 B）。

provider 不再做、也不需要做的三件事：推导 `<root>/<2hex>/<id>` 路径、校验 id 是 64 位小写十六进制、
碰文件系统。存储布局仍是 `attachments.AttachmentStore` 一处真源（R6）。

## 3. seam 边界与测试策略

- **seam ⑤（Provider 接口）**：既有 9 处附件判据（视觉开关、占位文案、缺失字节只换原因、文本内联上限、
  data URL 只编码一次、降级重发一次、无副本立即失败、后续轮次从副本起步）在改完注入方式后必须逐条原样通过——
  判据读的是请求体与失败详情，不读构造入参形状，所以它们就是「对外行为不变」的证据。
- **新增判据**（`tests/test_provider_import_boundary.py`，不跑网络、不起子进程之外的任何东西）：
  1. AST 扫 `src/mini_harness/provider/**`：任何模块都 MUST NOT import `mini_harness.attachments`；
  2. 同一扫描下，provider 的顶层依赖集合 ⊆ {events, contracts, provider}；
  3. 用 `sys.executable` 跑 `scripts/check-import-boundaries.py` 在一棵合成树（provider 模块里写回
     `from mini_harness.attachments import ...`）上退出码为 1 且 stderr 含 `provider -> attachments`——
     证明门禁规则没被改弱。
- **不测**：不测 `attachments` 的存储实现（`tests/test_attachments.py` 已有），不测宿主上传链路
  （`tests/test_cli_host_attachments.py` 已有），本 change 不碰它们。
