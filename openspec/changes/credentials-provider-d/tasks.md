# credentials-provider-d：tasks

基线 `change/credentials-provider-b2-split@30108b4`。只动 `src/mini_harness/credentials.py` 与 `tests/test_credentials.py`；不改 A/B/C 已落语义、不改 `build_provider` / `sanitized_environ` / 宿主 HTTP / `shell/src`。

## 6. keychain 兄弟后端（seam ⑤）

- [x] 6.1 seam + auto 探测：`CredentialBackend` / `KeychainBackend` / `detect_keychain`；file 仍是默认，兄弟后端异常或空值透明回落；先红 → 转绿

## 7. 收尾四项（本 change 未跑，理由见 REPORT）

- [ ] 7.1 真实端点验收
- [ ] 7.2 UAT（独立代理执行并判决）
- [ ] 7.3 变异测试一轮
- [ ] 7.4 Learning Gate
