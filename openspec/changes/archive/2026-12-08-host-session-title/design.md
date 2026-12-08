# host-session-title：设计

## 1. 形状（D1）

- `_session_entry(...)` 增加一个必填参数 `title: str`，返回字典多一个键 `title`；
  `GET /sessions`、`GET /sessions/{id}`、`POST /sessions/{id}/resume` 与
  `DELETE /sessions/{id}` 都经 `view()` / 索引条目，因此都带标题。其它八个键不变。
- `HostSession` 增加字段 `title: str | None = None`；`view()` 在它为 `None` 时回落
  `session_id[:8]`，因此任何构造路径漏赋值也不会返回空串。
- 不新增路由、不新增错误 code、不改任何既有状态码。
- 派生函数（纯函数，无 I/O）：

  ```python
  SESSION_TITLE_LIMIT = 80

  def derive_title(*candidates: object, session_id: str) -> str:
      """按顺序取第一个折叠后非空的候选；截 80 码点；全空回落 id 前 8 位。"""
  ```

  候选只接受 `str`；`str.split()` 折叠一切空白（含换行）并去首尾；折叠后为空跳过；
  超过 `SESSION_TITLE_LIMIT` 个码点时取前 80 个码点并追加 `…`（U+2026）。

## 2. 机制（D2）

赋值 / 派生点全部在 `session/host.py`：

1. **创建**：`create_session` 不赋标题（保持 `None`），`view()` 回落 id 前 8 位。
2. **首条消息**：`submit_message(handle, content, *, title: str | None = None)` 只在返回
   `MessageAccepted`（空闲起轮或入队）之后，若 `handle.title is None`，设为
   `title if title is not None else derive_title(content, session_id=...)`。失败路径（会话
   已结束、队列满 409）不碰标题。
3. **技能命令**：`expand_skill_command` 调
   `submit_message(handle, expanded, title=raw_input)`；标题只在消息被接受后设置，展开体
   `<skill_content …>` 永远不会成为标题。
4. **索引扫描**：`_scan_session_index` 已经逐条读日志：
   - 找首条 `type == "user/message"` 且来源是人类的记录：`payload["source"]` 是 `dict` 且
     `kind == "user"`，或者**缺少 `source`**（旧日志按人类消息处理）；
   - 取该记录之前最近一条 `command/run`，若其 `payload["name"]` 使
     `content.startswith(f'<skill_content name="{name}">')` 成立，取该命令的 `raw_input`；
   - 否则取该 `content`；
   - 没有人类消息时取 `start.payload.get("prompt")`；
   - 最后 `derive_title(..., session_id=...)` 兜底。
5. **子会话登记**：`register_child_session` 用同一套记录派生；子会话的
   `session/start.prompt` 是委派任务正文，因此标题等于该任务。

`read_events` 失败、日志为空、`session/start` 缺失时，索引扫描沿用现有行为（跳过该文件），
不新增错误面。

## 3. 语义（D3）

- `title` 永远非空：最差是 8 位十六进制。
- 标题是**派生值**，不写日志、不缓存到磁盘；同一个日志重启后重算得到相同结果。
- 活会话在首条消息被接受后固定标题；这里用 `None` 状态位而不是「等于 id 前 8 位」比较，
  避免用户首条消息恰好等于 id 前 8 位时被第二条覆盖。
- 被拒绝的空消息 / 429 不改变标题，也不占用「首条消息」名额，后续有效消息仍会生成标题。
- 注入的 `workspace-instructions` / `skill-catalog` 与目标轮次消息不参与标题。
- 标题不承诺唯一；不同会话可以有相同标题。
- 缺 `source` 的旧 `user/message` 按人类消息处理；显式字符串来源（`workspace-instructions` /
  `skill-catalog`）与 `kind == "goal"` 仍排除。
- 截断按 Python `len`（码点）计数，不保证字素簇完整；`…` 只在发生截断时出现。
- 标题内容来自用户输入、技能命令的 `raw_input` 或 `run` / 子会话的 prompt。

## 4. 面（D4）

- 宿主：列表 / 详情 / resume / delete 的响应多一个字符串字段；其它部分逐字节不变。
- 日志：零写入；`session/start`、`user/message`、`command/run` 的形状与写入时机不变。
- 模型：无关；不经过 provider，标题不进 `fold`。
- 人：壳侧栏可直接显示 `title`。

## 5. 资源与约束（D5）

- 索引扫描的额外成本是扫描到首条人类消息即停，不额外读盘。
- 活会话不读日志：标题只在提交 / 技能命令路径上计算一次。
- 派生是纯函数；`80` 与 `…` 是规格固定的值。

## 6. Seam 与测试策略（D6）

只写 seam ⑥（真子进程 + 真 HTTP 或手工日志夹具）：

1. 新建会话、未发消息：列表与详情的 `title` 都是 id 前 8 位。
2. 首条带换行与连续空格的用户消息：标题折叠为单空格。
3. 恰好 80 码点不截断；81 码点变成前 80 + `…`（长度 81）。
4. 同会话再发第二条消息：标题仍是第一条的摘要；首条消息恰好等于 id 前 8 位时同样不被覆盖。
5. 空消息被 400 拒绝后，再发一条有效消息：标题是有效消息的摘要（空消息不占名额）。
6. 手工日志夹具：只有 `workspace-instructions` / `skill-catalog` / `source.kind == "goal"`
   的 `user/message`，`session/start.prompt` 为空 → 标题回落 id 前 8 位。
7. 技能命令：`POST /sessions/{id}/commands` 调一个技能 → 标题是
   `/skill-name instruction`（`command/run.raw_input`），不是 `<skill_content`。
8. `run --provider mock` 造带 `session/start.prompt` 的已结束会话，host 用同一
   `--session-dir` 启动：列表标题等于 prompt 的折叠截断结果；纯空白 prompt 回落 id。
9. 子会话完成后出现在列表：标题等于委派任务正文的折叠截断结果（不是 id 前 8 位）。
10. 列表与详情的同一条 `title` 相等；既有八个字段与旧判据逐点不变。

## 7. 坏法清单（变异种子）

1. 标题固定返回 id 前 8 位 → 首条消息摘要判据变红。
2. 截断按字节而不是码点 → 中文 / emoji 边界用例变红。
3. 不折叠换行 / 连续空白 → 空白折叠判据变红。
4. 每条消息都覆盖标题 → 「第二条不改标题」判据变红。
5. 用 `title == session_id[:8]` 判断首条消息 → 首条恰等于 id 前缀时被第二条覆盖。
6. 不限定 `source.kind == "user"` → 注入消息 / 目标轮次消息成为标题。
7. 索引不读 `session/start.prompt` → `run` / 子会话标题退化。
8. 索引不读 `user/message` → 重启后标题退化。
9. 技能命令取 `<skill_content` 正文而不是 `raw_input`。
10. 允许空标题。

## 8. 已知会变红的断言

- 现有测试没有对会话条目做整字典相等断言（只取单键），新增键不会误伤。
- `resume` / `delete` 的响应会多出 `title`；若某条用例断言完整键集合，需要同步。
- 实现前先 `grep '"sessions"' tests/` 与 `set(.*session` 确认没有形状断言。

## 9. DSH 对齐

十项全部 `deferred`，逐项表与触发条件见
`docs/verification/host-session-title-dsh-review.md` 第二节。二手线索（三来源、只认人类
消息、user 来源钉住、标题不进模型输入、`readTitleSnapshots`）只作为工程依据，不写成
「已对齐」。
