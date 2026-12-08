# 验证契约

**日期**：2026-12-08。这是 propose 的契约页；独立复核通过后进入 apply。

## 目标

让会话列表 / 详情 / resume / delete 带上可读的 `title`：首条**人类**用户消息（技能命令取
`raw_input`，`run` / 子会话回退开场提示）的空白折叠 + 80 码点截断，兜底 id 前 8 位；
不写日志、不加事件。

## 可观察行为

1. 新建会话未发消息时，列表与详情的 `title` 都是 `session_id` 前 8 位（seam ⑥）。
2. 首条用户消息后，`title` 是折叠空白后的摘要；第二条消息不覆盖，首条恰等于 id 前 8 位
   的边界也不覆盖（seam ⑥）。
3. 恰好 80 码点不截断；81 码点截为 80 + `…`，总长 81（seam ⑥）。
4. 空消息被 400 拒绝后不占用标题名额，下一条有效消息仍生成标题（seam ⑥）。
5. 注入消息（`workspace-instructions` / `skill-catalog`）与目标轮次消息不生成标题（seam ⑥）。
6. 技能命令的标题是 `command/run.raw_input`，不是 `<skill_content …>` 正文（seam ⑥）。
7. `run --provider mock` 的已结束会话重启后从 `session/start.prompt` 派生标题；纯空白
   prompt 回落 id 前 8 位（seam ⑥）。
8. 子会话在列表里的 `title` 等于委派任务正文的折叠截断结果（seam ⑥）。
9. 列表 / 详情同一条的 `title` 一致；既有八个字段与旧判据逐点不变；resume / delete 的
   响应也带 `title`（seam ⑥）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | 创建会话后 `GET /sessions` 与 `GET /sessions/{id}` 的 `title == session_id[:8]` |
| 2 | 发 `"  帮我\n修一下   这个 bug  "` 后 `title == "帮我 修一下 这个 bug"`；再发一条不同消息并等 idle，`title` 不变；另一会话首条消息恰为 `session_id[:8]`，第二条不覆盖 |
| 3 | 80 码点消息后 `len(title) == 80`；81 码点消息后 `len(title) == 81` 且 `title.endswith("…")` |
| 4 | 发 `""` / `"   "` 得 400 `INVALID_ARGUMENT`，再发 `"真正的任务"` 后 `title == "真正的任务"` |
| 5 | 手工日志夹具只有注入 / goal 消息、`prompt` 为空，重启 host 后 `title == session_id[:8]` |
| 6 | `POST /sessions/{id}/commands` 调 `review 检查一下` 后 `title == "/review 检查一下"` |
| 7 | `run -p "任务" --provider mock` 后同一 `--session-dir` 起 host，`title == "任务"`；`run -p "   "` 的会话 `title == session_id[:8]` |
| 8 | 子代理完成后列表中的子会话 `title == 委派任务正文`，不是 `session_id[:8]` |
| 9 | 同一 id 在列表与详情中的 `title` 相等；旧字段取值不变；`POST resume` / `DELETE` 响应含 `title` |

## 坏法清单（变异种子）

1. 标题固定 id 前 8 位，不读首条消息。
2. 按字节截断，中文 / emoji 边界被切坏或长度不对。
3. 不折叠换行与连续空白。
4. 每条消息都覆盖标题。
5. 用 `title == session_id[:8]` 判断「还没有首条消息」，首条恰等于 id 前缀时被第二条覆盖。
6. 不限定 `source.kind == "user"`，注入消息 / 目标轮次消息成为标题。
7. 技能命令取 `<skill_content` 正文而不是 `raw_input`。
8. 索引不读 `session/start.prompt`，`run` / 子会话标题退化。
9. 索引不读 `user/message`，重启后标题退化。
10. 允许空标题。

## 不验什么

- 模型生成标题、手动改名 / pin、标题去重。
- 会话内容搜索、摘要全文、关键词高亮。
- 壳的侧栏布局、字素簇 / 宽度感知截断与样式。
- 排序、过滤、分页与其它字段语义；标题的密钥脱敏。

## 待裁决

- 已裁（2026-12-08）：只认人类消息；技能命令取 `raw_input`；`run` / 子会话回退 prompt；
  id 前 8 位兜底；80 码点 + `…`；标题不脱敏。
