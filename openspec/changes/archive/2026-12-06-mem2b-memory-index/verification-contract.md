# 验证契约：MEM2b 记忆索引

**一句话目标**：让索引模式只注入索引与 `Memory dir`、topic 按需读，同时保证 flat 模式逐字节零回归。

## 必须验证

1. **flat 零回归**：没有 marker（或 marker 不在首行）时，`memory/loaded` 的 payload 字段、渲染字节、
   四个动作的文件字节与事件序列与改动前逐点相同（用改动前的 golden，不自采改动后基线）。
2. **索引模式注入**：只注入索引正文 + 转义后的 `Memory dir:`，断言记忆正文不含任何 topic 正文；
   `<system-reminder>` 包装、引导语与 `Memory from:` 行沿用现有渲染；`kind` 与 `dir` 字段存在；
   压缩遮蔽后重发使用当前索引。
3. **marker 边界**：首行带可选 UTF-8 BOM 或行尾 `\r` 仍进入索引模式；marker 不在首行仍为 flat；
   散文 / 代码块里的同一链接不被当成索引行、不被改写。
4. **按需读**：模型按 `Memory dir:` 用标准文件工具读到 topic 正文；工具面没有 `read` 动作。
5. **写入一致性**：`write_topic` 新建后索引恰一行；同 slug 覆盖原位替换；同 slug 预置两行时写后
   合并为一行且保留首个位置；`delete_topic` 先后删索引行与文件；topic 文件已缺失时仍删索引行并
   返回 `OK`。两个新动作不要求先读、无 digest CAS。
6. **半写可解释**：分四个分支各测一次——`write_topic` 第一笔（topic）失败 / 第二笔（索引）失败，
   `delete_topic` 第一笔（索引）失败 / 第二笔（文件）失败；结果是 `TOOL_IO_FAILED`，详情说清哪一侧
   完成、哪一侧未完成；不回滚。不得把两步写成一次原子事务。
7. **模式互斥**：flat 下 `write_topic` / `delete_topic`、index 下 `add` / `replace` / `remove` /
   `consolidate` 都返回 `MEMORY_INDEX_MODE`；详情分别说明当前模式与应改用的动作（两个方向各一条）。
8. **围栏与审批**：`read-only` 拒绝、`ask` 先问人、计划模式拒绝；索引与 topic 均不变。
9. **预算**：索引按 scope 字符上限且**计入 marker 行**；topic 按 16 KiB；边界值与超限各一条；
   80% 提示与截断 marker 按模式分叉（flat 指 consolidate / remove，index 指 delete_topic / 收缩索引）。
10. **`replay`**：索引模式会话重放与日志里的 `context/assembled` 逐点相等，不读当前文件。

## 坏法清单（做完但不对的样子）

- 注入索引的同时把 topic 正文也拼进 `content`；
- 索引行用裸子串识别，把散文里的链接一起改写；
- 索引预算排除 marker 行，于是允许超限写入；
- 同 slug 多行合并后保留最后一行的位置，或直接追加第三行；
- `delete_topic` 在 topic 文件缺失时返回 `EDIT_TARGET_NOT_FOUND`，留下索引漂移；
- 把「topic 写成功、索引失败」报成一次原子失败，或静默回滚文件。

## 不验证（明确写出）

- 不验证「索引挑得好不好」、topic 划分是否合理、召回语义相关性；这些是模型行为，由 UAT 观察，不作
  确定性判据。
- 不验证 lint / split / 迁移 / CAS（本 change 不做）。
- 不验证向量或排序召回（deferred）。

## 真实端点与 UAT

- 真实端点按 `docs/CURRENT.md` 的 provider 配置；场景：预置 marker 与两个 topic → 新会话问一个只有
  topic 里才有答案的问题 → 观察模型是否按 `Memory dir:` 读 topic 后回答；再调用 `write_topic` /
  `delete_topic` 验证索引一致。
- UAT 场次手册：`docs/verification/mem2b-memory-index-uat.md`；执行与判决都由独立代理完成。
- **关键场次归属待人工裁决**：涉及文件删除（`delete_topic`）与绝对路径暴露的场次，开跑前 MUST 先问
  人「继续代跑还是人来跑」；人未确认前不得把这些场次记为通过。
