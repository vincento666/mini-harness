# credentials-provider-b2：tasks

基线 `change/credentials-provider-b1b@937bc21`。只动 `src/mini_harness/cli/` 与 `tests/`；不改 B1a/B1b 已落语义、不改 `turn_loop` / `protocol` / `shell/src`。

## 4. 宿主 provider 存储的迁移（seam ⑥ + ⑤）

- [x] 4.2 v1→v2 迁移：先写凭据并读回确认，再原子替换；失败保留 v1 并用旧 token 服务；`.bak` 0600；迁移那次启动绑定成功后删（F1）

## 7. 收尾四项（本 change 未跑，理由见 REPORT）

- [ ] 7.1 真实端点验收
- [ ] 7.2 UAT（独立代理执行并判决）
- [ ] 7.3 变异测试一轮
- [ ] 7.4 Learning Gate
