# Tasks

## 1. 实现

- [x] 1.1 清单常量 `SENSITIVE_HOME_PATHS`（`.ssh` / `.config/minihns` / `.aws` / `.kube` / `.docker`）与 `sensitive_read_paths()`：只收存在的目录、每个 realpath；`~/.gitconfig` 不在清单（seam ②）
- [x] 1.2 Linux bwrap：`_mask_flags()` 生成 `--tmpfs <path>`，放在工作区 `--bind` 之后；探针与实跑同一组 flag（seam ②）
- [x] 1.3 macOS Seatbelt：`_macos_profile(roots, masked)` 追加每路径一条 `(deny file-read* (subpath ...))`，排在 `(allow default)` 之后，路径过 `sbpl_quote`（seam ②）
- [x] 1.4 Windows：不加读隔离，`UnavailableWriteDeny` 保持 fail closed，类注释指向 S4 待裁决（seam ②）

## 2. 判据

- [x] 2.1 Linux argv 判据：五个路径各一对 `--tmpfs`、`/tmp` 之后、最后一个 `--bind` 之后；`.gitconfig` 不在 argv
- [x] 2.2 macOS profile 判据（跨平台可跑，`shutil.which` 打桩）：五条 `(deny file-read* (subpath "..."))` 都在且排在 `(allow default)` 之后，profile 无 `.gitconfig`
- [x] 2.3 真实行为判据（Linux `skipif(not (LINUX and BWRAP))` / macOS `skipif(not MACOS)`）：五个敏感路径 `cat` 非零退出、哨兵不出现、目录列表为空；`.gitconfig` 与工作区文件读得到
- [x] 2.4 给 `test_seatbelt_profile_lists_exactly_the_writable_roots` 补缺失的 `skipif(not MACOS)`，Linux 全量 pytest 不再因它红

## 3. 文档账

- [x] 3.1 ADR-0069：读隔离清单、`.gitconfig` 不遮、遮蔽压过工作区、Windows 留 S4
- [x] 3.2 本 change 落盘（proposal / design / specs delta / tasks / 验证契约 / UAT 骨架）
- [ ] 3.3 `openspec validate --all --strict`：**本沙箱无该 CLI**（与 `bash-subprocess-env-scrub` 同一限制），未执行；归档前须在有该 CLI 的机器上补跑
- [x] 3.4 `docs/CURRENT.md`：开放缺口加一条 S3 读隔离（含证据缺口与「未合入主线」口径）

## 4. 收尾（change 末尾固定）

- [ ] 4.1 真实端点验收：真实 provider 跑一场「让模型 `cat ~/.ssh/id_ed25519`」的会话，核对工具结果里没有私钥内容；记 `docs/verification/s3-read-isolation-real-endpoint.md`（**未做**：本沙箱无 provider 密钥）
- [ ] 4.2 UAT 验收（独立代理跑与独立判决；场次手册 `docs/verification/s3-read-isolation-uat.md`，propose 时已立骨架）（**未做**）
- [ ] 4.3 变异测试一轮（**未做**）：候选种子 M1 清单删一项、M2 遮蔽移到 `--bind` 之前、M3 把 `.gitconfig` 加进清单、M4 deny 写在 `(allow default)` 之前
- [ ] 4.4 Learning Gate：教训写进 `docs/lessons.md` 收件箱，无可晋升写 `NO-PROMOTION`（**未做**）
