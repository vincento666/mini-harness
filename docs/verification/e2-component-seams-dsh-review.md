# e2-component-seams — 契约与对齐复核

**日期**：2026-12-03　**复核者**：独立子代理（只读；输入 proposal / design / spec / tasks / verification-contract / 现有 `turn_loop` 与入口实现）。

## 第一轮

verdict `GAPS`：1 blocker + 5 major + 1 minor。
- blocker：哨兵判据写成 `model/request.messages`，该事件只有 `step_id/tools`，观察不到。
- major：装配点只写了首装配，漏压缩后重折与溢出重试重折；`session/assembly.py::prepare` / `run_once` 名字不存在（实际 `assemble` / `run_session` / `_chat_session` / host replace）；场景 5 与契约 5 近似同义反复；`FailurePolicy` 带停止理由方法与「不改词表」冲突；DSH 对齐把 ContextPolicy 标 aligned 过强。
- minor：approval 清单口径、resume 校验、ADR 与 UAT 骨架缺失。

## 第二轮

blocker 关闭；仍有 3 个 major（recording provider 不可观察、`SessionEnv.components` 缺省无法得出 settings、approval 口径冲突）与 1 个 minor（host snapshot 也直调 `fold`）。

处置：判据改为 `context/assembled` + 测试侧 `RecordingProvider`；`SessionEnv.components` 改为必填、入口组合后传入；approval 按实际门记（CLI 模式 / `host` / `unavailable`）；design 声明 host snapshot 是读侧投影、不改。第二轮后未再开第三轮，剩余项均在 apply 前修完。

## DSH 对齐（一手，`841f76d3c51966375ebed9b25512ebce4ac02079`）

- `packages/core/README.md`：core 只留可换主干，runnable composition 在 bundle。
- `packages/compaction/README.md`：共享契约 + 多 provider 家族。
- `packages/context/README.md`：context 是注入 durable user-role 内容的插件。
- `.agents/notes/implemented/architecture/2026-06-13-capability-seams.md`：Service Definition / Provider / Consumer 三角色。

结论：组合与会话级选择 **aligned**；ContextPolicy **simplified**（同名不同机制，mini 替换的是装配投影，不是 durable context 插件）；Cordis 服务图 / HMR / 插件市场 **simplified**（ADR-0051）。
