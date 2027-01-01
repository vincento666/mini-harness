# provider-import-boundary：tasks

> 一个切片一个红→绿提交，提交信息带 task 编号。门禁类判据的「红」是修复前实测输出，
> 「绿」是修复后退出码 0 与输出原文。本 change 只动 `src/mini_harness/provider/openai_compat.py`、
> `src/mini_harness/attachments.py`、`src/mini_harness/session/assembly.py`、`tests/` 与本目录。

## 1. 钉边界（seam ⑤ Provider 接口）

- [x] 1.1 红：新增 `tests/test_provider_import_boundary.py`（AST 扫 provider 包 + 合成树跑门禁脚本）；
      修复前实跑红——`provider` 包 import 了 `mini_harness.attachments`
- [x] 1.2 绿：provider 去依赖后同一文件转绿；合成树判据始终绿（证明门禁规则未被改弱）

## 2. provider 去依赖（seam ⑤）

- [x] 2.1 红：`scripts/check-import-boundaries.py` 退出码 1，报
      `provider -> attachments（provider 只允许 contracts, events）：src/mini_harness/provider/openai_compat.py`
- [x] 2.2 绿：删掉 `from mini_harness.attachments import ...`；两个内联上限与 `_is_image` 迁入本模块（值不变）；
      `attachment_root: Path | None` 换成 `read_attachment: AttachmentReader | None`；门禁退出码 0
- [x] 2.3 `attachments.py` 删除两个常量与 `is_image`（全仓唯一使用者是 provider）；`read_from_root` 保持不变

## 3. 装配层接线（seam ⑤）

- [x] 3.1 `session/assembly.build_provider` 签名不变，在该层把 `attachment_root` 转成
      `partial(read_from_root, attachment_root)` 注入；`session/host.py` 四个调用点不动
- [x] 3.2 `tests/test_provider_openai.py` 的 9 处构造改注入读取能力；既有附件判据逐条原样通过

## 4. 读数

- [x] 4.1 修前/修后 `scripts/check-import-boundaries.py` 实跑输出（见本文件末尾「实测输出」）
- [x] 4.2 相关测试（`test_provider_openai.py` / `test_attachments.py` / `test_cli_host_attachments.py` /
      `test_session_assembly.py`）修前修后读数
- [x] 4.3 全量门禁：`ruff format --diff src tests`、`ruff check src tests`、`mypy --strict src`、
      `coverage erase → run -m pytest -q → combine → report --fail-under=94`
- [x] 4.4 `openspec validate provider-import-boundary --strict` 通过

## 5. 收尾四项（归档前做，本 change 只登记）

- [ ] 5.1 真实端点验收：本 change 改的是 provider 的构造入参与依赖方向，请求体与失败面逐点不变；
      真实端点判据按 ADR-0022/0024 在归档前跑（需真实端点与密钥，本轮不代做）
- [ ] 5.2 UAT 验收（独立代理跑与判决；场次手册 `docs/verification/provider-import-boundary-uat.md`）
- [ ] 5.3 变异测试一轮（记录 `docs/verification/provider-import-boundary-mutation.md`）：
      候选变异 = 把注入的读取能力换回「provider 自己拼 `<root>/<2hex>/<id>` 路径」
- [ ] 5.4 Learning Gate：归档前判定是否有可提升的教训

## 实测输出

基线与修后都在同一工作树、同一环境（`uv run --frozen`，Python 3.13.3）实跑。

**依赖方向门禁**

- 修前（`17a81158`）：退出码 1 —
  `provider -> attachments（provider 只允许 contracts, events）：src/mini_harness/provider/openai_compat.py`
- 修后：退出码 0 — `依赖方向校验通过：` 且 `provider -> events`（`scripts/check-import-boundaries.py` 未改动）

**四道门禁（修后）**

- `ruff format --diff src tests` → `215 files already formatted`，退出码 0
- `ruff check src tests` → `All checks passed!`，退出码 0
- `mypy --strict src` → `Success: no issues found in 78 source files`，退出码 0
- 全量：`34 failed, 2180 passed, 13 skipped in 545.01s`；`coverage report --fail-under=94` → `TOTAL 12421 628 94.94%`，退出码 0

**与修前的对照**

- 修前全量：`34 failed, 2176 passed, 13 skipped`；`TOTAL 12417 624 94.97%`
- 34 条失败的**集合逐条相同**（`diff` 结果为空；全部是 skills 发现相关的既有环境性失败，单跑
  `tests/test_skills.py` 53 passed）
- 通过数 +4 = 本 change 新增的 4 条判据（3 条边界判据 + 1 条「未注入读取能力」判据）
- 覆盖率 94.97% → 94.94%（均高于 94 地板、退出码 0）；定向覆盖率确认本 change 新增的
  provider / assembly 语句全部被覆盖，0.03pp 的差值未能归因到具体行，记为遗留项

**相关测试（修前 105 passed → 修后 106 passed）**：`tests/test_provider_openai.py`、
`tests/test_attachments.py`、`tests/test_cli_host_attachments.py`、`tests/test_session_assembly.py`。

**红证**：`tests/test_provider_import_boundary.py` 在 `origin/main` 的源码树上实跑
`2 failed, 1 passed`（两条 import 判据红、合成树门禁判据绿）；修后 `3 passed`。

**openspec**：`openspec validate provider-import-boundary --strict` → `Change 'provider-import-boundary' is valid`。
