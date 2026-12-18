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

## 独立验收复跑（2026-12-18，独立验收方记录；栈 head 见下）

对象：`#84 05419d78`（base `08ed1b75`）、`#85 683620f6`、`#86 1bbff7cd`。三条分支的 `shell/` 树两两零差异，故壳侧读数对三支共用；Python 侧逐支各跑一遍。

| 项 | #84 05419d78 | #85 683620f6 | #86 1bbff7cd |
|---|---|---|---|
| pytest 全量 | 1740 passed / 29 skipped / **1 error\*** | **1758 passed / 29 skipped / 0 failed** | 1767 passed / 29 skipped / **1 error\*** |
| coverage `--fail-under=94` | **94.35%** | **94.44%** | **94.38%** |
| ruff format / check | 0 / All checks passed | 0 / All checks passed | 0 / All checks passed |
| mypy `--strict src` | Success, 73 files | Success, 73 files | Success, 73 files |
| tsc `--noEmit` | 0 | 同（壳树零差异） | 0 |
| vitest | **735 passed / 91 files** | 同 | 735 passed / 91 files |
| Playwright 主套件 | **83 passed / 5 skipped**（5 条 skip 是 `E2E_EVIDENCE` 开关的证据用例） | 同 | 同 |
| Playwright p15 | 6 passed / **2 failed** | 同 | 同 |
| Playwright resume | **4 passed** | 同 | 同 |
| `openspec validate image-attachment-alignment --strict` | valid | valid | valid |

\* flaky：`tests/test_cli_web.py::test_user_token_cannot_open_data_plane`（「进程未优雅退出：-15」），单独重跑 1.53s 通过；#84 的 `src/` + `tests/` 与 nightly 逐字节相同（`git diff --name-only 08ed1b75 05419d78 -- src tests` 为空），h85 全量也通过，故判为负载相关 flake，与本次改动无关，记入 Known Issues。

**p15 两例失败是基线既红**，不是本 change 引入：同一配置在 nightly `08ed1b75` 导出副本上重跑得到相同的 2 failed（`permission-switch.spec.ts:126` 期望侧栏头 3 个按钮、实际 4；`permission-switch.spec.ts:218` 设置浮窗）。属 nightly 自身的过期判据，另记问题单。

**openspec 版本口径**：`npx --yes @fission-ai/openspec@1.6.0-beta.1 validate … --strict`（与仓库历史「40 项全绿」的读数一致）通过；latest `2.4.1` 在本 change 上因「Requirement 正文 >500 字符」判失败，但它在 nightly 基线同样是 9 passed / 31 failed，属版本口径差异，不据此判本 change 不合格——版本待钉定。

**独立行为探针**（自写，不复用 change 自带断言，全部 PASS）：内核 36 条（尺寸解析、`~fb-` 拆分、预算口径逐值、字节分档、降级与缓存）+ 流式 3 条（415→副本 200 / 415+415 / 400-unsupported）+ 壳单测 10 条（阈值边界、格式选择、拒绝文案、上传头名 ≤120）+ 真 canvas 浏览器 3 条（U1/U2/U3）。

## 偏差说明（切分相对 `9852c7c`）

- **文件**：`shell/e2e/v15-attachments.spec.ts`。
- **现象**：`git diff 9852c7c 1bbff7cd -- shell/e2e/v15-attachments.spec.ts` 比 nightly 自身 drift（`git diff 24db8fe 08ed1b75 -- <同文件>`）**多删 8 行**——用例「文本附件上传后随消息带 id」里 `page.route("**/api/sessions/*/messages", …)` 的 202 桩被一并移除。
- **原因**：nightly 的该用例已改走真实 `POST /sessions/*/attachments` 上传（原先固定的 `att-1` 会被宿主按「附件 id 必须来自本会话真实上传」拒绝）；真实 id 随消息发出后，`/messages` 必须打到真实宿主，留着桩会让这条断言失去意义。
- **影响**：仅测试侧；主套件 83 passed / 5 skipped 实测通过，产品代码零差异。
- **其余三个 blob 不同文件**（`Composer.tsx` / `controller.ts` / `stores/app.ts`）的 patch-id 与 nightly drift **完全相同**，差异只来自 rebase 到 `08ed1b75`；本栈 30 个改动文件里其余 26 个 blob 与 `9852c7c` 逐字节相同。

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
| U1 | 640×480 PNG 上传体与源文件**逐字节相同**，`Content-Type: image/png`，未出现二次编码 | 浏览器探针（页面内 canvas 造 640×480 PNG，经 composer 真上传，比较上传体 `base64` 与源字节） | **PASS** |
| U2 | 4096×2048 `screenshot.png`：主文件 **PNG 2048×1024**；另有 JPEG 2048×1024 副本先上传（PNG→JPEG 降级副本） | 浏览器探针解析上传体 IHDR / SOF0，两次请求依次为副本与主文件 | **PASS** |
| U3 | 6000×4000 `IMG_0001.jpg`：**单次**上传 JPEG **2048×1365**，照片类无副本 | 浏览器探针解析 SOF0 | **PASS** |
| U4 | `.bmp` / `.svg` 给「不支持该图片格式：只接受 PNG / JPEG / GIF / WebP」，未落到文本分支、未上传 | 单元探针 `prepareAttachment`（两例）；浏览器级复用主套件 `v15-attachments.spec.ts` 的 vision-off 与 PDF/DOCX 用例（通过）。本场未单独造 `.bmp`/`.svg` 浏览器样本，判据层级记于此 | **PASS**（单元级；浏览器级复用既有 e2e） |
| U5 | 415→200 时第 2 次请求为 `data:image/png`；415+415 **恰好 2 次请求**且 `detail` 含「模型不支持该图片格式」「已自动降级一次」；无副本 415 只发 1 次；400 `unsupported image` 降级一次；400 `stream_options` 不被误判；降级后下一轮首请求即副本；**流式路径同样成立** | 非流式 6 场 + 流式 3 场 `httpx.MockTransport` 探针。**界面级文案未观**：真实厂商端点仍 deferred，见上节 | **PASS**（seam ⑤；真实那一半 deferred） |
| U6 | 512²=350、2048²=5593、4096×2048=11185、6000×4000=32000；4×2048²=22372 > 4096；旧附件按 64 KiB / 512 KiB / 4 MiB 分档 256 / 768 / 1536 / 2560；4000 B 文本=1000 | `estimate_tokens` / `image_token_estimate` 探针 10 条，逐值与 `max(ceil(w·h/750), 85+170·tiles)` 相等 | **PASS** |

**总判决：PASS**（U1–U6 全 PASS）。

判决边界（不掩盖）：

- **U5 的真实那一半仍是 deferred**——本环境没有可用厂商密钥，「模型真的对 WebP 回 415」未实测；界面级错误文案同样未观，PASS 只覆盖 seam ⑤ 的请求形状与失败结果。
- **U4 的浏览器级样本未单独造**（`.bmp`/`.svg`），由单元探针覆盖；PDF/DOCX 的浏览器行为沿用既有 e2e。
- p15 的 2 例失败与 CLI web 的 1 次 flake 均已归因到基线/环境，见上文。
