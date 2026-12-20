# credentials-provider-b1b：tasks

基线 `change/credentials-provider-b1a@d87e172`。只动 `src/mini_harness/cli/` 与 `tests/`。

- [x] 4.1b 自定义记录的 `api_key_env` 与 F2 派生键名；记录不再留 token
- [x] 4.3 凭据失败 `CREDENTIALS_UNAVAILABLE` / `CREDENTIALS_WRITE_FAILED` → 500，响应不含值
- [ ] 4.2 迁移与 `.bak` —— `change/credentials-provider-b2`
- [ ] 7.1–7.4 收尾四项（未跑，见 REPORT）
