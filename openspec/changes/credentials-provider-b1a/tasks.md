# credentials-provider-b1a：tasks

基线 `change/credentials-provider-a2@de42df2`。只动 `src/mini_harness/cli/` 与 `tests/`。

> **中间态：不可单独发布 / 合入**（自定义记录仍带 token、失败仍是 400；由 B1b 收口）。

- [x] 4.1a 预设记录的 v2 形状与 `api_key_env` 引用；`has_token` 存在性；锁内写；删除只清无引用键
- [ ] 4.1b 自定义记录的键名与 F2 派生 —— `change/credentials-provider-b1b`
- [ ] 4.3 `CREDENTIALS_*` → 500 —— `change/credentials-provider-b1b`
- [ ] 4.2 迁移与 `.bak` —— `change/credentials-provider-b2`
- [ ] 7.1–7.4 收尾四项（未跑，见 REPORT）
