# credentials-provider-c：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。本 change 只动 `shell/src`、`shell/tests` 与规格，不改 `src/`。

## 1. 壳组件（seam：components）

- [x] 1.1 `ProviderForm` 保存成功后立即清空 `token` 与 `hostToken`；失败保留；第二次保存（选模型）请求体不带 token；先红（`StartDialog.test.tsx` 断言第二次调用 token 为 undefined）→ 转绿
- [x] 1.2 错误 detail 与模型列表 detail 渲染前用本次输入值遮蔽为 `***`；先红（错误行含密钥）→ 转绿
- [x] 1.3 存储与正文判据：`localStorage` / `sessionStorage` / `document.body` / 所有 `input.value` 都不含该密钥；既有「编辑不回显」「列表只显示存在性」用例保持绿
- [x] 1.4 验收修复 C-01：选模型阶段的第二次保存 / 设为默认失败也遮蔽；`secrets` 用 ref 活到模型确认结束，成功后清 ref；输入框仍在成功时清空；先红（错误行含 `sk-second-save`）→ 转绿
- [x] 1.5 验收修复 C-02：C 的 spec delta 收窄为「密钥 detail 的壳侧遮蔽」，清空/存储/编辑语义改为引用父 change 的「密钥输入只写不读且提交即清」，不改父 change 文本
- [x] 1.6 补齐验修复 I-1/I-2 判据：模型列表 detail、设为默认失败、首开宿主令牌失败三条遮蔽用例；行为不变

## 2. 门禁（壳）

- [x] 2.1 `cd shell && npm ci` 退出码 0
- [x] 2.2 `cd shell && npm run typecheck` 退出码 0
- [x] 2.3 `cd shell && npm run test` 全绿（`UV_FROZEN=1`：默认 `uv run` 会重新解析已 yanked 的 aiohttp 而失败，与本次改动无关，见 REPORT）
- [x] 2.4 `cd shell && npm run build` 退出码 0
- [ ] 2.5 `uv run openspec validate credentials-provider-c --strict`：本环境 openspec CLI 不可用（`uv run` 无此命令、`uvx --from openspec` 无此包），未跑

## 3. 收尾（change 末尾固定，随父 change / B 完成）

- [ ] 3.1 真实端点验收：保存 → 新会话生效 → 切模型生效；A2 上宿主的受管凭据落盘依赖 B，未跑
- [ ] 3.2 UAT：独立代理跑并独立判决；场次骨架见 `docs/verification/credentials-provider-c-uat.md`，未跑
- [ ] 3.3 变异一轮：删清空、改遮蔽、去存储判据三个种子，未跑
- [ ] 3.4 Learning Gate：写进 `docs/lessons.md` 收件箱，未跑

## 4. 交付

- [x] 4.1 导出 A2..HEAD 的 patch / bundle、numstat、测试日志、sha256 与 REPORT 到共享盘（不 push、不 force）
