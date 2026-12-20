# main-area-collapse-alignment：真实端点（1.8）

- **结论：BLOCKED（PWF，环境缺凭据）**——本轮无法接真实 provider 回放，1.8 仍未完成，未勾选
- 日期：2026-12-19；执行：测试工程师独立会话
- 目标：真实 provider 跑一轮含「思考 + 工具 + 压缩」的会话，复看折叠 / 展开 / hover 与 mock 一致

## 阻塞证据（可复核）

| 检查 | 命令 | 结果 |
|---|---|---|
| 密钥变量 | `env \| grep -c '^OPENROUTER_API_KEY='` | `0` |
| 本机约定密钥文件 | `~/.config/minihns/openrouter.env` | 不存在 |
| 端点可达性 | `curl https://openrouter.ai/api/v1/chat/completions`（无 Authorization） | `HTTP 401`，`{"error":{"message":"No cookie auth credentials found","code":401}}` |
| harness 真实调用 | `minihns run --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY --proxy "$HTTPS_PROXY" ...` | 退出码 `2`：`INVALID_ARGUMENT: 环境变量 OPENROUTER_API_KEY 未设置或为空：--provider openrouter 需要密钥` |

结论：网络出口与端点本身可达，阻塞点是本沙箱没有真实 provider 凭据；不是壳或 host 的行为缺陷。

## 解除阻塞后要跑的场次

1. `set -a && . ~/.config/minihns/openrouter.env && set +a`（不打印密钥）；起真实 `minihns host --http --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY --proxy "$HTTPS_PROXY"` + `minihns web` + 重建的 `shell/dist`。
2. 发送一条会先思考、再调 `write`、并触发压缩的消息（或复放一份真实会话日志）。
3. 按本 change 的 UAT 表复看：
   - 折叠态无正文 / payload / 计数 / 计时进 DOM；
   - 展开后轮统计与工具 `+N −N` 同一行；
   - 箭头 `12×12`、`stroke 1.7`、距标题 `6px`、折叠 `0°` / 展开 `90°`；
   - hover / focus 只升文字与箭头，无底色、无下划线；
   - 完成标题 `已完成，用时 …`；`ABORTED` 为静态「已停止」；
   - 长 URL / 长串不横向溢出。
4. 证据写入 `docs/verification/main-area-collapse-alignment-real-endpoint.md` 的实测表（替换本文件的 BLOCKED 段），1.8 才可勾选。

## 与 1.9 的关系

1.9 的独立 UAT 已在 mock 日志栈上完成并给出 `ISSUES`（见 `main-area-collapse-alignment-uat.md`）；真实端点这一半未跑，因此本 change 不满足「真实端点 + UAT」两半都通过的归档条件。

## 2026-12-19 复验（d2edbea）再次确认

- 新 head 复验时环境仍未提供 `OPENROUTER_API_KEY`，`~/.config/minihns/openrouter.env` 仍不存在；`minihns run --provider openrouter ...` 仍退出 2。
- 折叠块修复的 UAT 已在 mock 日志栈复判 PASS（见 `main-area-collapse-alignment-uat.md`），但 1.8 这一半仍未完成；本 change 不满足「真实端点 + UAT」两半都通过的归档条件。
