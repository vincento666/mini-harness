# credentials-provider-b1：tasks

基线 `change/credentials-provider-a2@de42df2`。只动 `src/mini_harness/cli/` 与 `tests/`；不改 `turn_loop`、`protocol`、`shell/src`。

## 4. 宿主 provider 存储（seam ⑥）

- [x] 4.1 `providers.json` v2：记录带 `api_key_env`、不带 token；保存写凭据；`has_token` 只看存在性；删除只删无引用键；`GET /providers` 九键不变
- [ ] 4.2 v1→v2 迁移与 `.bak`（F1）——**stacked 的 B2**（`change/credentials-provider-b2`）
- [x] 4.3 失败面（本支负责的一半）：坏凭据文件 → 500 `CREDENTIALS_UNAVAILABLE`；写锁超时 → 500 `CREDENTIALS_WRITE_FAILED`；响应不含值

## 7. 收尾四项（本 change 未跑，理由见 REPORT）

- [ ] 7.1 真实端点验收
- [ ] 7.2 UAT（独立代理执行并判决）
- [ ] 7.3 变异测试一轮
- [ ] 7.4 Learning Gate
