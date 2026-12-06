# 验证契约：MEM2b 记忆索引

## 必须验证

1. **flat 零回归**：没有 marker 时，`memory/loaded` 的 payload 字段、渲染字节、四个动作的文件字节与
   事件序列与改动前逐点相同。
2. **索引模式注入**：只注入索引正文 + `Memory dir:`，断言注入 `content` 不含 topic 正文；`kind` 与
   `dir` 字段存在；压缩遮蔽后重发使用当前索引。
3. **按需读**：模型按 `Memory dir:` 用标准文件工具读到 topic 正文；工具面没有 `read` 动作。
4. **写入一致性**：`write_topic` 新建与同 slug 覆盖后索引恰一行；`delete_topic` 同时删索引行与文件；
   topic 或索引超限时不写半份。
5. **半写可解释**：topic 写成功但索引失败、索引更新成功但文件删除失败时，结果是 `TOOL_IO_FAILED`
   且详情说清哪一侧完成；不回滚。
6. **模式互斥**：flat 下 `write_topic` / `delete_topic`、index 下 `add` / `replace` / `remove` /
   `consolidate` 都返回 `MEMORY_INDEX_MODE`。
7. **围栏与审批**：`read-only` 拒绝、`ask` 先问人、计划模式拒绝；索引与 topic 均不变。
8. **预算**：索引按 scope 字符上限；topic 按 16 KiB；边界值与超限各一条。
9. **`replay`**：索引模式会话重放与日志里的 `context/assembled` 逐点相等，不读当前文件。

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
