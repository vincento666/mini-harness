# image-attachment-alignment UAT

**独立执行与判决**：执行者与判决者都不是实现者；本文件由独立代理填写，实现者只准备场次。
**环境**：真实 `minihns host` + 壳（Playwright Chromium）；图片用仓库内生成的小样本，不依赖外网。
**证据**：截图落在 `docs/verification/image-attachment-alignment-shell/`，命令输出贴在本表。

## 场次

### U1 原图不被转码

- 操作：选一个 640×480、200 KiB 的 PNG；拦截 `POST /sessions/*/attachments`。
- 观察：上传体字节与源文件 SHA-256 相同；`Content-Type: image/png`；tag 显示 `PNG`。
- 判据：逐字节相同，且不是 WebP。

### U2 超大截图降采样后仍是 PNG

- 操作：选一个 4096×2048 的 PNG（文件名含 screenshot）；上传后检查请求体。
- 观察：解码出的长边为 2048，mime 为 `image/png`。
- 判据：长边 ≤2048 且格式 PNG。

### U3 过大照片是 JPEG

- 操作：选一个 6000×4000 的 JPEG。
- 观察：上传体长边 2048，mime `image/jpeg`。
- 判据：格式与尺寸同时成立。

### U4 未知类型显式拒绝

- 操作：选 `.bmp`、`.svg`、`.pdf` 各一个。
- 观察：三条「不支持」提示，均未发上传请求。
- 判据：无乱码文本、无上传。

### U5 降级一次后失败可见

- 操作：用 stub OpenAI 端点，第一次对 `image/webp` 回 415，第二次回 200；再用一个始终 415 的端点。
- 观察：成功场第二次请求是 `data:image/png`；失败场界面/错误详情含「模型不支持该图片格式」「已自动降级一次」。
- 判据：请求次数分别为 2 与 2，失败文案两句话都在。

### U6 触发线随尺寸变化

- 操作：同一会话分别只发一张 512² 与一张 2048² PNG，读 `context/assembled` 前的预算读数（或 `estimate_tokens` 单测输出）。
- 观察：后者估算严格更大。
- 判据：数值差等于公式预期。

## 门禁实测（实现者记录，不是验收判决）

| 门禁 | 命令 | 结果 |
|---|---|---|
| 壳单测 | `cd shell && UV_NO_SYNC=1 npx vitest run` | 86 文件 / 729 用例全绿 |
| 壳类型 | `cd shell && npx tsc --noEmit` | 退出码 0 |
| 壳构建 | `cd shell && npm run build` | `dist/` 产出，退出码 0 |
| 壳浏览器 | `cd shell && UV_NO_SYNC=1 npx playwright test e2e/v15-attachments.spec.ts` | 7 passed（含 1440/720 截图） |
| 内核测试 | `.venv/bin/python -m pytest -q` | 1639 passed, 29 skipped |
| 覆盖率 | `coverage run -m pytest -q` → `combine` → `report --fail-under=94` | TOTAL **94.08%** |
| ruff | `ruff format --diff` / `ruff check src tests` | 无差异、All checks passed |
| mypy | `mypy --strict src` | Success: no issues found in 67 source files |
| 规格校验 | `openspec validate --all --strict` | **未执行**：本机没有 `openspec` CLI，`uvx openspec` 在索引里也找不到这个包 |

## 真实端点

**deferred**（2026-12-18）：本任务环境没有可用的 provider 密钥（只有 `MINIHNS_E2E_KEY` 这类桩值），接不上真实端点，因此「模型真的对 WebP 回 415」这一场没有实测。不冒充通过；接上密钥后按 U5 复跑，并把 `model/retry` 与失败详情原文贴回本表。

替代证据（非验收）：seam ⑤ 的 `test_provider_openai.py` 用 `httpx.MockTransport` 覆盖 415 → 副本 → 200 / 两次 415 → 可见失败 / 后续轮直接副本 / 无副本不重试；判据钉请求体里的 `data:image/png` 与失败详情两句话。

## 如何执行

```bash
# 壳单测 + 类型 + 构建
cd shell && UV_NO_SYNC=1 npx vitest run && npx tsc --noEmit && npm run build

# 浏览器验收（U1/U4 与 1440/720 截图；截图落在 docs/verification/image-attachment-alignment-shell/）
cd shell && UV_NO_SYNC=1 npx playwright test e2e/v15-attachments.spec.ts

# 内核四道门禁
.venv/bin/python -m ruff format --diff src tests
.venv/bin/python -m ruff check src tests
.venv/bin/python -m mypy --strict src
.venv/bin/python -m coverage erase && .venv/bin/python -m coverage run -m pytest -q \
  && .venv/bin/python -m coverage combine \
  && .venv/bin/python -m coverage report --fail-under=94 --show-missing
```

**环境注意**：本机 `uv run` 的依赖解析在 `python_full_version >= 3.15` 这一支失败（aiohttp 预发布被 yank），所以跑 e2e 与 pre-commit 都要带 `UV_NO_SYNC=1` 复用已装好的 `.venv`；这是环境问题，不是本 change 的改动。

**已知缺口（不判失败，写进 Known Issues）**：跨重启后 `session/host.py::_seed_attachments` 只从日志恢复 `id/name/mime/bytes`，重新引用旧附件时新的 `StoredAttachment` 不带 `width/height/fallback_*`；该文件在本 change 的写域之外（并行写域），因此重发旧附件时预算可能走字节分档、模型拒绝时没有副本可降级（会 fail-loud）。

## 观察表

| 场次 | 结果 | 证据 | 判决 |
|---|---|---|---|
| U1 |  |  |  |
| U2 |  |  |  |
| U3 |  |  |  |
| U4 |  |  |  |
| U5 |  |  |  |
| U6 |  |  |  |

**总判决**：待执行。
