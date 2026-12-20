# credentials-provider-c：proposal

> 基线 `change/credentials-provider-a2@de42df2`。本 change 只动 `shell/src`、`shell/tests` 与规格，不改 `src/`、不改 `protocol`、不新增端点。它是 `credentials-provider` 壳侧切片的 C 段：key 输入只写不读。

## Why

- **成功后没清**：`ProviderForm` 已把 token 以 `type="password"` 提交给 `POST /api/providers`，但保存成功只 `setSaved(created)` 就进模型步骤（`shell/src/components/ProviderForm.tsx:121-138`）；组件状态里仍留着用户刚输入的密钥，第二次保存（选模型）还会把它再上送一遍。父 change 的 web-shell 规格要求「提交成功后立即清空」，实现差这一步。
- **渲染边界没人守**：宿主错误 detail 理论上不含密钥，但壳是最后一道渲染边界；detail 一旦回显输入值，页面就会显示。需要壳侧按本次输入值兜底遮蔽。
- **A2 的宿主接口已够壳用**：`POST /api/providers` 已存在且响应只有 `has_token`；缺 token 时 `record_from_body` 沿用同 id 旧值（`src/mini_harness/cli/provider_store.py:223-225`），所以成功后清空不会丢掉刚保存的 key。密钥真正写进受管凭据文件属父 change task 4（B），不在本切片。

## What Changes

1. `ProviderForm` 在第一次 `POST /providers` 成功返回后立即清空 API Key 与宿主访问令牌输入；失败保留输入以便重试。
2. 渲染宿主错误 detail 与模型列表 detail 前，把本次输入过的值替换成 `***`；不回显、不写 localStorage/sessionStorage、不进 URL/日志（现状已满足，补判据）。
3. 只显示存在性：设置页维持「已保存密钥 / 未填写密钥」，编辑时输入留空并提示「已保存密钥，留空则继续使用」。
4. 规格：`web-shell` 新增 Requirement「密钥 detail 的壳侧遮蔽」——只补渲染兜底；清空、存储禁令与编辑不回显引用父 change 的同名口径「密钥输入只写不读且提交即清」，不另立一条重叠要求。
5. 测试：组件测试用 mock 的 store action 判「第二次保存不带 token」「失败保留且遮蔽」「浏览器存储与正文无值」。

## 明确不做

- 不改宿主 `POST /providers` 的落盘形状，不做 v1→v2 迁移，不写 `$MINIHNS_HOME/.credentials.yaml`（父 change task 4 / B）。
- 不做掩码预览、密钥轮换、审计视图；不改 `protocol`、不加端点。
- 不改设置页列表、启动引导流程与模型选择步骤的其它行为；不新增 E2E。
- 本切片门禁只到壳的 `npm ci` / `typecheck` / `vitest` / `build`；真实端点、UAT、变异与 Learning Gate 随父 change 收尾。

## 依赖与分工

- **依赖 B**：A2 上宿主仍把 token 内联在 `providers.json` v1；受管凭据文件写路径（父 change task 4）在 B。C 只保证壳不回读、不留存、不回显；组件测试 mock `saveProvider`，不依赖宿主实现。
- **语义前提**：保存模型时请求体不带 token，宿主沿用同 id 旧值。A2 的 `provider_store.record_from_body` 与 B 的目标规格都保留这条；若该前提回退，表现为选完模型后 `has_token` 变 false，本 change 的测试会先红。

## DSH 对照

- **aligned**：DSH 的 credentials 面只回答存在性（`has_token`），密钥输入是一次性提交、不回读；本 change 不新增机制，只把该口径落成壳的可测判据。
- **simplified**：不做 keychain 后端与掩码预览（父 change 已定）。
- **无对照**：错误 detail 的客户端遮蔽是 mini 的兜底；DSH 由服务端保证 detail 不含值。

## 风险与代价

- 成功后清空后，模型步骤的第二次保存不带 token，依赖宿主「缺 token 沿用旧值」；A2/B 都满足，回退会被测试发现。
- 遮蔽只针对本次输入过的完整值；宿主若返回密钥的变换形式（前缀、哈希），壳无法识别。边界写进 design §4。
