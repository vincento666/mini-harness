# credentials-provider-c：design

## 1. 插入点（基于 `change/credentials-provider-a2@de42df2`）

| 位置 | 现状 | 本 change 的改法 |
| --- | --- | --- |
| `shell/src/components/ProviderForm.tsx:101-142` `submit` | 保存成功后 `setSaved` 即进模型步骤，token / hostToken 仍在 state | 成功后 `setToken("")` + `setHostToken("")`；失败保留 |
| `shell/src/components/ProviderForm.tsx:28-34` `readableError` | 只去 `CODE:` 前缀 | 新增同文件纯函数 `redactSecrets(text, secrets)`，只做字符串替换 |
| `shell/src/components/ProviderForm.tsx:139-154` 错误与 detail | 直接渲染宿主 detail | 渲染前用本次输入值遮蔽 |
| `shell/src/components/SettingsPanel.tsx:130-144` | 只显示「已保存密钥 / 未填写密钥」 | 不改，作为「只显示存在性」的既有事实写进判据 |
| `shell/tests/components/StartDialog.test.tsx` | 无成功后清空/遮蔽判据 | 新增两条组件测试 |

## 2. 形状

组件内只有两个临时值，且都不离开组件：

- `token`：API Key 输入（`type="password"`、`autoComplete="off"`）。
- `hostToken`：首次引导的宿主访问令牌输入。
- `submittedSecrets`（ref）：本次提交过的值，`submit` 写入、`confirmModel` 读取，成功 `onDone` 前清空；不落存储。

新增纯函数：

```ts
function redactSecrets(text: string, secrets: readonly string[]): string
```

- 入参 `secrets` 是本次提交前从两个输入框取的非空值；空串跳过。
- 用 `split/join` 做字面替换，输出把命中片段换成 `***`；不做正则、不碰未命中的文本。

## 3. 机制

`submit` 的固定顺序：

1. 本地校验（预设缺 key / 自定义缺端点或模型）不读宿主、不清输入。
2. 取 `secrets = [token.trim(), hostToken.trim()]`，存进 `submittedSecrets` ref；输入框随后清空，ref 只活到模型确认结束，不落任何存储。
3. 需要时先 `onHostToken(hostToken.trim())`；身份失败保留输入、显示既有文案。
4. `saveProvider(inputWith(...))`：
   - 返回 `null`：错误 detail 去 `CODE:` 前缀后用 `secrets` 遮蔽，再进 `provider-error`；输入保留。
   - 返回记录：**先** `setToken("")`、`setHostToken("")`，再 `setSaved(created)`，然后拉模型列表。
5. 模型列表的 `detail` 也用同一 `secrets` 遮蔽后再渲染；`已回落静态列表` 的既有去噪保留。
6. 选模型后的 `confirmModel` 从 ref 取同一组 `secrets`：第二次 `saveProvider` 失败与设为默认失败的两处 `provider-error` 都先遮蔽；成功 `onDone` 前清空 ref。

为什么先清再拉列表：写路径已经成功，输入框里的密钥使命结束；后面的 `POST /providers/{id}/models` 与 `POST /providers/{id}/default` 都由宿主用已保存的记录完成，不需要壳在 state / DOM 里继续持有 key。ref 只留一份用于遮蔽宿主 detail 的字面值，随模型确认结束或组件卸载消失。

## 4. 语义与边界

- **只写不读**：壳没有任何 `GET` 会取回密钥；`ProviderView` 只有 `has_token`（`shell/src/runtime/types.ts:60-71`）。本 change 不新增读取路径。
- **存储**：API Key MUST NOT 进 `localStorage` / `sessionStorage` / URL / 页面正文 / 浏览器控制台。宿主访问令牌按既有鉴权机制存 `minihns.web.token`（`shell/src/runtime/http.ts:36-57`），不属于本条的禁止范围；本条只要求它的输入框在保存成功后清空。
- **遮蔽范围**：只针对本次输入过的完整字面值。宿主若返回密钥的前缀、哈希或其它变换形式，壳无法识别——服务端仍须保证 detail 不含值（父 change host-api 规格）；壳的遮蔽是最后一道兜底，不是替代。
- **失败语义**：`CREDENTIALS_WRITE_FAILED` / `CREDENTIALS_UNAVAILABLE` / `INVALID_ARGUMENT` 都保留输入；错误文案只显示宿主 detail（去码、遮蔽后），不含「保存失败」以外的自造诊断。
- **编辑**：`provider` 传入时不预填 token；`keepsToken` 只看 `saved.has_token` 与当前输入是否为空，不读回密钥。
- **第二次保存**：选模型时 `inputWith` 的 `token` 为空 → 请求体省略 token；A2 的 `provider_store.record_from_body` 与 B 的目标规格都沿用同 id 旧值。

## 5. 依赖 B

A2 的 `POST /providers` 仍把 token 内联在 `providers.json` v1；「密钥写进 `$MINIHNS_HOME/.credentials.yaml`、`providers.json` 升 v2」是父 change task 4（B 分支）。本 change 的壳契约与 A2 已一致，组件测试 mock `saveProvider`，不依赖受管文件；B 合入后不需要改壳。

## 6. 测试策略（seam：components）

`shell/tests/components/StartDialog.test.tsx` 新增：

- **保存成功后不再上送**：第一次保存带 `token`；选模型触发第二次 `saveProvider` 时 `token` 为 `undefined`；`localStorage` / `sessionStorage` / `document.body` / 所有 `input.value` 都不含该值。
- **失败保留并遮蔽**：`saveProvider` 返回 `null` 且 `providersError` 回显密钥时，密码框仍保留原值，`provider-error` 显示 detail 但密钥变 `***`。
- **第二次保存失败也遮蔽**：首次保存成功、选模型后第二次保存失败且 detail 回显密钥时，`provider-error` 含 `***`、不含密钥；存储仍无值。
- 既有「切换模式/预设清空」「编辑不回显」「响应只有 has_token」用例保持绿。

红证：三条新用例在实现前分别红于「第二次保存仍带 token」「首次失败错误行含密钥」「第二次失败错误行含密钥」。

## 7. 不验什么

- 不验真实宿主落盘（`providers.json` / 受管凭据文件）——属 B 与父 change。
- 不验 E2E、真实端点、UAT、变异——随父 change 收尾；本切片只跑壳四道门禁。
- 不验浏览器 DevTools 的 network 面板人工观察——组件测试只判壳侧不存储、不渲染。
