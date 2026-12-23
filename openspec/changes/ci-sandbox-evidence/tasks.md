# ci-sandbox-evidence：tasks

## 1. 实现

- [x] 1.1 `strategy.matrix` 改 `include:` 三端并带 per-OS `timeout`（windows 20 / ubuntu 20 /
      macOS 40），job 级 `timeout-minutes: ${{ matrix.timeout }}`；`runs-on` 保持 `${{ matrix.os }}`
- [x] 1.2 新增 `装 bubblewrap` step：`if: runner.os == 'Linux'`，
      `sudo apt-get update && sudo apt-get install -y bubblewrap`，位于 pytest 之前
- [x] 1.3 其余 step 逐字不变，`macos-latest` 保留
- [x] 1.4 `on.push.branches` 追加 `trial/**`（`f4b81075`）：trial 是试运行写分支（S2–S5 都落在
      `trial/agent-rd`），不含它 trial 上的提交没有 CI 证据；`pull_request` 与
      `workflow_dispatch` 不变

## 2. 判据（本地）

- [x] 2.1 YAML 可解析，`matrix.include` 恰三条且 `os` 逐项相等（seam ⑥ 的 CI 运行环境；
      判据见 `verification-contract.md` §1）
- [x] 2.2 `timeout` 取值 20 / 20 / 40，job `timeout-minutes` 取 `matrix.timeout`，
      `runs-on` 仍取 `matrix.os`
- [x] 2.3 带 `if` 的 step 只有两个：`装 bubblewrap` 条件只认 Linux，命令含 `apt-get update`
      与 `apt-get install -y bubblewrap`，且在 pytest 之前；`失败时上传 junit` 是
      `if: failure()`；其余 step 序列与改动前逐项一致
- [x] 2.4 `on.push.branches` 恰为 `main` / `change/**` / `trial/**`，`pull_request` 与
      `workflow_dispatch` 与改动前逐项一致
- [x] 2.5 pytest 全量写 `--junitxml=junit-<os>.xml`；失败时 `actions/upload-artifact@v4`
      按 OS 上传（名称与路径都含 `${{ matrix.os }}`，`if-no-files-found: ignore`）；
      `matrix` / `timeout` / bubblewrap 步骤不动

## 3. 文档账

- [x] 3.1 本 change 落盘（proposal / tasks / 验证契约），无 spec delta
- [x] 3.2 `docs/CURRENT.md` 的「开放缺口」补一行本 change 状态（未合入主线）
- [ ] 3.3 `openspec validate --all --strict`：**本沙箱无该 CLI**，未执行；归档前须补跑

## 4. 收尾（change 末尾固定）

- [ ] 4.1 真实端点验收（**未做**：本 change 不触模型调用，等 CI 与 provider 环境）
- [ ] 4.2 UAT 验收（**未做**：场次骨架已落 `docs/verification/ci-sandbox-evidence-uat.md`，
      四场都等 CI；观察表未填、未判决）
- [ ] 4.3 变异测试一轮（**未做**：候选「删掉 bubblewrap step」「ubuntu 预算改 40 而 macOS 改回
      20」「`if` 改成 `runner.os == 'Windows'`」「`timeout-minutes` 写死 20」，等 CI 能跑后记录）
- [ ] 4.4 Learning Gate（**未做**：等本轮 CI 证据齐后写入 `docs/lessons.md` 收件箱）
