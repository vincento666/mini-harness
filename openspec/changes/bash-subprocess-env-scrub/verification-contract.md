# bash-subprocess-env-scrub：验证契约

**日期**：2026-12-15。补账 + 严格档（问题单 F1–F5）。

## 0. 目标与证据等级

**一句话目标**：让模型能跑的 `bash` 命令看不到宿主凭据类环境变量，同时不误伤运行必需与语义无关的同名片段。

**可观察行为（按 seam）**：

1. `subprocess_env()` 的返回值：敏感名剔除、非敏感名保留（seam ②）。
2. `bash -c env` 的真实子进程输出：与第 1 条同口径（seam ②）。
3. 受限 `exec` 路径的环境与 shell 路径同口径（seam ②）。
4. 文档账：ADR-0068 取代 0046、CURRENT 状态改口（不是代码判据）。

**证据等级**：1–3 = 跑到（pytest）；真实端点与 UAT = **未做**（见 `tasks.md` §4）；DSH 参照 = inferred（本沙箱无源码副本，沿用 ADR-0046 的行号引用）。

## 1. 判据（seam 映射）

| 行为 | 坏法清单 | 判据 |
|---|---|---|
| 六类漏网名被剔除 | 词根表漏 `AUTH` / `CREDENTIALS` / `PAT` / `KUBECONFIG` / `CERTIFICATE`；只测旧的四词根 | 单元层六个名字不在 `subprocess_env()`；子进程层 `\n<名字>=` 缺席且哨兵值整份不出现 |
| 词边界不误伤 | 退回子串匹配；只断言名字在、不钉值 | `MONKEY=banana`、`KEYSTONE=kept`、`TOKENIZERS_PARALLELISM=false` 逐行出现 |
| 必需变量保留 | 顺手剔除 `HOME`/`LANG`；`PATH` 用裸子串断言 | `\nHOME=/tmp/minihns-home\n`、`\nLANG=C.UTF-8\n`、`\nPATH=` 逐行命中 |
| 两条路径同口径 | 只给 shell 那条传 `env` | 受限 `exec` 路径的输出不含 `OPENROUTER_API_KEY` / `MINIHNS_`，`VISIBLE_MARKER` 仍在 |

## 2. 不验什么

- 不验值级泄露（自定义变量名不含词根、值里带密钥）——ADR-0068 记代价。
- 不验 Windows 真实子进程（`env` 是 POSIX 命令）。
- 不验 `scripts/eval` 的 `verifier.py`（问题单 F6，评测轨另立项）。

## 3. 待裁决

- 无（口径由问题单 F1–F4 给定；ADR-0068 已记简化代价）。
