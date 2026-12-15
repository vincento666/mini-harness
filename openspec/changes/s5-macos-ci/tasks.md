# Tasks

## 1. 实现

- [x] 1.1 `.github/workflows/gates.yml` 的 `matrix.os` 增加 `macos-latest`，其余步骤与
      ubuntu / windows 完全一致（seam ⑥ 的 CI 运行环境；实现提交 `c19f2531`）
- [x] 1.2 文件顶部注释与覆盖率步骤文案改为「各端」，写明 macOS 端是 S5（同一提交）

## 2. 判据

- [x] 2.1 本地 YAML 可解析、`matrix.os` 恰为三端且 `runs-on` 仍取 `matrix.os`
      （规划层，本机可跑；见 `verification-contract.md`）
- [ ] 2.2 macOS CI 实跑：Seatbelt 的 `skipif(not MACOS)` 判据由 skip 变 pass，且 macOS 端
      `TOTAL` 出现在步骤摘要与 annotation 里（**未做**：等 CI）

## 3. 文档账

- [x] 3.1 本 change 落盘（proposal / tasks / 验证契约）
- [ ] 3.2 `openspec validate --all --strict`：**本沙箱无该 CLI**，未执行；归档前须在有该
      CLI 的机器上补跑
- [ ] 3.3 `docs/CURRENT.md`：本 change 是 CI 配置，暂不单列一行；随 S5 后续验收再补

## 4. 收尾（change 末尾固定）

- [ ] 4.1 真实端点验收（**未做**：等 macOS CI 与 provider 环境；本 change 不触模型调用）
- [ ] 4.2 UAT 验收（**未做**：等 macOS CI；场次手册待 propose 后补）
- [ ] 4.3 变异测试一轮（**未做**：候选是「删掉 `macos-latest`」「把 `runs-on` 写死成
      `ubuntu-latest`」「macOS 端跳过 pytest」，等 CI 能跑后记录）
- [ ] 4.4 Learning Gate（**未做**：等本轮 CI 证据齐后写入 `docs/lessons.md` 收件箱）
