# Tasks（骨架，待调研与人裁后细化）

## 0. 调研与人裁（未开始）

- [ ] 0.1 DSH 一手资料复核：profile / preset 如何决定工具集；`toolUpdate` 语义；宿主能力声明面。
  产物：`docs/verification/host-tool-gating-dsh-review.md`，结论只用 aligned / simplified / deferred。
- [ ] 0.2 provider 调研：openai 兼容接口与 qwen3.8-27b 是否支持 deferred tools / tool search。
- [ ] 0.3 人裁五项：能力来源、缺失工具表现、延迟加载协议、未知工具结果词、`present` 是否彻底移除。
- [ ] 0.4 UAT 场次骨架：`docs/verification/host-tool-gating-uat.md`。

## 1. 宿主能力声明（seam ① / ⑥）

- [ ] 1.1 判据：`run` / headless 会话没有 `present` / `ask_user`；host 会话有；能力出现在
  `session/start` 投影里
- [ ] 1.2 按人裁来源实现能力声明，跑绿 1.1

## 2. 注册表裁剪（seam ②）

- [ ] 2.1 判据：未声明能力的工具不出现在 `ToolRegistry.specs()`；调用它得到人裁的结果词
- [ ] 2.2 在 `build_registry` / 会话装配处裁剪，跑绿 2.1

## 3. schema 延迟加载（seam ② / ⑤）

- [ ] 3.1 判据：首包只发目录（或人裁的协议形状）；加载后 full schema 才出现；未加载调用失败可读
- [ ] 3.2 按人裁协议实现，跑绿 3.1
- [ ] 3.3 判据：provider 不支持时退回全量 schema，行为不变
- [ ] 3.4 补回退判据，跑绿 3.3

## 4. 规格与文档

- [ ] 4.1 `assistant-tools` / `tool-pipeline` / `host-api` 的 spec delta
- [ ] 4.2 `docs/reference/` 工具面与宿主能力章节更新
- [ ] 4.3 ADR：若延迟加载成为默认路径，记录取舍与 provider 兼容代价

## 5. 收尾四项（模板）

- [ ] 5.1 真实端点验收（qwen3.8-27b，至少一场工具面裁剪 + 一场延迟加载）
- [ ] 5.2 UAT 验收（人跑）
- [ ] 5.3 变异测试一轮
- [ ] 5.4 Learning Gate
