# Tasks

## 0. 调研与人裁（完成）

- [x] 0.1 DSH 对照：二手汇编有 `sessionTitle` / `readTitleSnapshots` / `sessionListMetadata`
  与「三来源、只认人类消息、user 来源钉住、标题不进模型输入」线索，无一手赋值点；十项全
  `deferred`。产物：`docs/verification/host-session-title-dsh-review.md`。
- [x] 0.2 取舍（2026-12-08）：只认 `source.kind == "user"`；技能命令取 `command/run.raw_input`；
  `run` / 子会话回退 `session/start.prompt`；兜底 id 前 8 位；空白折叠，超 80 码点截断加 `…`。
- [x] 0.3 UAT 场次骨架：`docs/verification/host-session-title-uat.md`。
- [x] 0.4 探针：`_session_entry` 有三个调用点（索引扫描、子会话登记、`HostSession.view()`），
  三处都要传 `title`；现有列表判据没有整字典相等断言。

## 1. 标题派生（seam ⑥）

- [ ] 1.1 判据：新会话的列表 / 详情 `title` 都是 id 前 8 位；首条
  `"  帮我\n修一下   这个 bug  "` 后标题是 `"帮我 修一下 这个 bug"`；恰好 80 码点不截断、
  81 码点变 80 + `…`；第二条消息不覆盖（含首条恰等于 id 前 8 位的边界）；空消息 400 后
  再发 `"真正的任务"`，标题是 `"真正的任务"`
- [ ] 1.2 实现 `derive_title` 与 `SESSION_TITLE_LIMIT`，接入活会话首条消息；跑绿 1.1
- [ ] 1.3 坏法覆盖：固定 id 前 8 位、按字节截断、不折叠空白、每条消息都覆盖、
  用 `title == id[:8]` 判断首条消息

## 2. 来源过滤与技能命令（seam ⑥）

- [ ] 2.1 判据：只有 `workspace-instructions` / `skill-catalog` / `source.kind == "goal"`
  消息的日志重启后标题是 id 前 8 位；技能命令 `review 检查一下` 的标题是
  `/review 检查一下`，不是 `<skill_content` 开头
- [ ] 2.2 实现人类来源过滤、技能命令 `raw_input` 路径；跑绿 2.1
- [ ] 2.3 坏法覆盖：不限定 `source.kind == "user"`、技能命令取展开体

## 3. 索引与子会话（seam ⑥）

- [ ] 3.1 判据：`run --provider mock` 造带 `session/start.prompt` 的已结束会话，host 用同一
  `--session-dir` 启动后 `title` 等于 prompt 的折叠截断结果；纯空白 prompt 回落 id 前 8 位；
  子会话 `title` 等于委派任务正文；列表与详情同一条 `title` 一致
- [ ] 3.2 实现索引扫描与 `register_child_session` 的标题派生；跑绿 3.1
- [ ] 3.3 坏法覆盖：索引不读 `user/message`、不读 `session/start.prompt`、允许空标题

## 4. 回归与形状（seam ⑥）

- [ ] 4.1 判据：既有字段（`status` / `workspace` / `created_at` / `last_seq` / `turns` /
  `parent_session_id` / `depth`）与旧判据逐点不变；resume / delete 响应也带 `title`
- [ ] 4.2 跑全量受影响用例并修既有断言（若有形状断言）
- [ ] 4.3 坏法覆盖：`title` 写进日志 / 新增事件 / 改其它字段

## 5. 收尾

- [ ] 5.1 真实端点验收：真实 host + mock provider 造会话，跑 1–4 组判据（产物
  `docs/verification/host-session-title-real-endpoint.md`）
- [ ] 5.2 UAT 验收（独立代理跑与独立判决；场次 `docs/verification/host-session-title-uat.md`）
- [ ] 5.3 变异测试一轮，记录 `docs/verification/host-session-title-mutation.md`
- [ ] 5.4 Learning Gate：写入 `docs/lessons.md` 收件箱或 `NO-PROMOTION`
- [ ] 5.5 文档收尾：`docs/prd-web-shell.md` OQ2 记落地结论（PRD:331 的「20 字」与 80 码点
  对齐），`docs/reference/runtime-layers-and-control-plane.md` 的字段清单补 `title`，
  `docs/CURRENT.md` 归档条目
