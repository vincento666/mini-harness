# subagent-live-registration 归档证据重建清单

**状态：reconstructed（重建产物，不冒充原提交 `17ab62b`）**

- **base**：`edba530b5b6b0c3eacb03fe1c286aec8949b8ded`（`exp/agent-team-0.1.5`）
- **原提交**：`17ab62bdabb728d8c28a7fa0b2920fee0035a6c4`，在本 sandbox 已丢失；本目录的四份 docs 按同一范围与结论重建
- **生成时间**：2026-12-20T09:28:43+08:00（本轮按 B 修正后重新生成）
- **分支**：`change/subagent-live-registration-archive`（重建临时分支；导出后由有凭据会话推同名新分支）
- **head**：本文件所在 commit（`git rev-parse HEAD`；patch 与外部 manifest 记录完整 SHA）
- **范围**：只改 `docs/**`；不改 `src/`、不改 `openspec` 判据、不重拍 D1–D10
- **本轮按 B 修正**：此前「`scripts/real-endpoint-verify.py` 不存在」的判断作废（当时只看了没有 `3c29a36` 的分支）。real-endpoint 主记录已改为实际脚本；脚本 mode `100644`，用 `python scripts/real-endpoint-verify.py ...` 调用；缺 key 实测退出码 2 + `CONFIG_ERROR`。
- **真实端点**：BLOCKED（缺 provider 密钥；脚本探针实际退出码 2，R1–R3 未跑）

## 文件清单与校验和

| 文件 | 作用 | SHA-256 |
| --- | --- | --- |
| `docs/verification/subagent-live-registration-dsh-review.md` | 十项对照 + ADR-0071–0073 + Phase 2 三形状；DSH 依据带 URL + `fcc0ad46` | `734df9a8ac2cb640fe12e17577ccdcdfcd4acaf8ff1421d547e1fab072a03364` |
| `docs/verification/subagent-live-registration-code-review.md` | Standards / Spec 两轴；`PASS WITH FINDINGS`，四条 finding | `b2625f37db78f1544160ecacfed79a0dccaf227bb362e55e61b2d1edadb45dd5` |
| `docs/verification/subagent-live-registration-real-endpoint.md` | BLOCKED 骨架；以实际脚本为主入口，记录 usage、退出码与实际探针原文 | `00e68b731b879bdf403e9cd8b1251ee78d9a799dfa3374de44b3a93d3b4adeeb` |
| `docs/adr/0071-shared-delegation-base-two-policy-surfaces.md` | 「再议触发条件」补 `subagent/descriptor` 等价物 | `4df5c48a9a46decbd926197a0d4421222a5081dc3d25a93970a9860f9703dbd8` |

## 导出物

共享盘目录中的 `0001-*.patch`、`diffstat.txt`、`name-only.txt`、`sha256.txt` 与外部 `manifest.txt` 由 `git format-patch edba530..HEAD --stdout` 及 `git diff` 生成；patch 自身的 SHA-256 在 `sha256.txt` / `manifest.txt` 中记录（patch 不能包含自己的哈希）。
