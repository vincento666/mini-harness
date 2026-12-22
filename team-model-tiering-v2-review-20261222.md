# 独立审核：`change/team-model-tiering-v2` 合入证据（两轮，2026-12-22）

**审核者**：测试工程师（独立会话，未参与实现与证据制作）
**第一轮**：`547eb54` 三份验收文档（被测 `56f164f`）→ **ISSUES**（1 项必须补、1 项记录后放行、3 处文档瑕疵）
**第二轮**：返修 `4ef3cd2`（`56f164f..4ef3cd2` 快进三笔）→ **PASS**
**纪律**：只读；未改文档、未推分支、未建 PR；`UV_FROZEN=1 uv run --frozen`

---

# 第二轮（返修复核）

## 0. 取码与快进核对

```bash
$ git fetch origin refs/heads/change/team-model-tiering-v2
$ git log --oneline -4 origin/change/team-model-tiering-v2
4ef3cd2 docs(team-model-tiering): 返修订正 UAT/变异/收尾任务（4.1–4.5）
dfbf62e test(team): 重载候选在 mock 下写 model 整表拒绝（1.3 重载侧）
96ee005 docs(team-model-tiering): 补 4.1 真实端点、4.3 变异、4.4 Learning Gate 与 UAT 九行证据
56f164f fix(team): 派生期按绑定模型重建 provider，模型在线上生效

$ git merge-base --is-ancestor 56f164f 4ef3cd2 && echo ok   # ok
$ git rev-list --count 56f164f..4ef3cd2                      # 3
```

快进关系成立，无 `+`/`-` 改写痕迹。改动面：`96ee005` = 3 份文档（+387/−33，与第一轮审核的包内 patch 同）；`dfbf62e` = 只加 `tests/test_team_preset_reload_candidates.py`（+44）；`4ef3cd2` = 3 份文档 + `tasks.md`（+93/−28）。

## 1. 新判据是否真落在重载路径 + 变异可复现 —— **成立**

**落在重载路径**（读了代码，不是看名字）：`tests/test_team_preset_reload_candidates.py:108-151`

- `_lead()`（`test_team_preset_hot_reload.py:51-68`）以 `AssemblyRequest(provider="mock", …)` 建**宿主会话**，再从活对象取 `lead.env.components.subagent.team_presets`（`catalog`）；
- 用例在 `_lead` 之后**改写配置文件**再 `team_spawn`，断言的是 `catalog.revision == old_revision`、两次派生的 `session/start.tools` 与旧表一致、已派生成员 `session/start` 逐字不变、`stderr` 恰好一行 `rejected` 且 `code=CONFIG_INVALID_VALUE`、`active_revision == old_revision`、`detail` 含 `mock` 与 `explorer`；
- 与装配期那条（`test_team_presets.py::test_a_team_model_binding_under_mock_is_a_config_failure`，打 `build_team_presets`）**不是同一条**：它打的是 `TeamPresetCatalog._candidate`（`config/assembly.py:435-460`）把 `provider=self._provider` 传给 `build_team_presets` 这一步。判据文件的模块 docstring 也写明「本文件只压候选被拒绝之后派生照旧」。

**变异红绿我独立复现**（`git archive 4ef3cd2` → 独立 venv，`_candidate` 的 `provider=self._provider` 改 `provider=None`）：

```
=== 0. 收集数 ===
47 tests collected            # 5 文件：model_tiering 7 + presets 17 + catalog 11 + reload_candidates 8 + hot_reload 4
=== 1. 基线 ===
47 passed in 5.05s
=== 2. 变异 ===
FAILED tests/test_team_preset_reload_candidates.py::test_a_mock_candidate_with_a_model_rejects_the_whole_table - AssertionError
1 failed, 46 passed in 4.25s
=== 3. 还原 ===
a7818f3d76a35e315081f01cb01a69cc0678d3d16ffa3fac6886e93ae3c00822  src/mini_harness/config/assembly.py
47 passed in 4.23s
```

计数、变红判据名、还原哈希（`a7818f3d76a35e31…`）与 `mutation.md` 的 M10 记录逐项一致；装配期那条 `test_a_team_model_binding_under_mock_is_a_config_failure` 在变异下**仍绿**（46 条里的），说明新判据确实专门杀重载侧的退化。

**一处可改进（不阻塞）**：变异下失败点不是用例自己的 `assert catalog.revision == old_revision`，而是下一次派生在 `subagent.py:230` 的 `assert parent.endpoint is not None` —— 因为 `_spawn_ok(second)` 排在 revision 断言之前，变异把非法候选放行后（stderr 已打 `applied bf00bb5b→c560a262`）派生直接炸。杀灭有效，但报错指向生产代码的断言而不是缺陷本身。建议把「revision 不变 / 只有一行 rejected」的断言挪到第一次 `team_spawn` **之前**（或先断言 `lines[0]["outcome"] == "rejected"`），红的时候就能自解释。

## 2. 上轮文字问题是否如实改了 —— **五处全改，无残留**

| 上轮指出的问题 | 订正后的样子（`96ee005..4ef3cd2`） | 判定 |
| --- | --- | --- |
| U7 事件计数 12/11 vs 实测 13/9 | 父 **13** 种逐项列出（含 `session/end`），子 **9** 种 = 父去掉 `assistant/chunk`、`user/message`、`tool/call`、`tool/result`；附录 B 表内也标「13 种，订正自原 12」 | 已改，且推导正确 |
| 两处「重跑通过 / 3 passed」缺原始输出 | 新增「附录 C」贴出两条真实 pytest 原文（各 `1 passed`），real-endpoint §3 的「3 passed」订正为「`1 passed`，见附录 C」，并自认「单节点不可能 3 passed」 | 已改；我重跑两节点 `2 passed in 0.85s`，与附录 C 同形 |
| 附录 B 无基线原始件 | 附录 B 加引用块：`raw/base-run/` 为空、「零回归成立」在原始件补回前**不成立**；观察表行 9 也标（附录 B **未验证**） | 已降级，不伪 PASS |
| U3 的「0 个日志」 | U3 实测段、观察表 3/4/5 行、未验证清单第 4 条共四处标 **inferred**，并写明「退出码 2 保证会话在创建前失败，由此推得」 | 已改 |
| mutation「漏杀未验证」措辞错位 | 改为单调性论证：「子集已红 ⇒ 全量必红…全量只多给杀伤半径」，并区分 C-10 那次的「判据不足」与本轮的「未跑全量」 | 已改，与我的判断一致 |

顺带核过：`tasks.md` 4.1–4.5 已勾，4.5 明确写「本返修轮不执行 archive，delta 已在分支上 validate 全绿，sync 留待归档」——没有把归档说成已完成。

**一处仍然存在的小张力（不阻塞）**：观察表行 9 判决列仍是 PASS，而附录 B 说「零回归成立不成立」。行内已带「（附录 B 未验证）」，但建议判决列写成「PASS（仅本侧 measured 部分）」，免得下游把整行当全量通过。

## 3. `--all` 失败清单与基线逐项比对 —— **无新增红**

```
$ cd <tip 4ef3cd2> && openspec validate team-model-tiering --strict
Change 'team-model-tiering' is valid

$ openspec validate --all --strict   # tip
Totals: 20 passed, 30 failed (50 items)
$ openspec validate --all --strict   # 基线 9fc16b5 导出副本
Totals: 20 passed, 30 failed (50 items)

$ diff val_base.txt val_tip.txt     # 全文逐字比对
（无输出）
字数: tip=29462 base=29462
```

**结论**：30 项红的**项名、条数、失败原因**与基线 `9fc16b5` **逐字相同**，无新增红、无减少；失败内容全是既有的 `⚠ WARNING`（Requirement 文本超 500 字符、`Purpose` 占位符），与测试无关。

**需要修正一句表述**：文档说「`--all` 30 红全落在本 change 未触碰的条目上」——字面不准。这 30 项里包含 `spec/config-layering` 与 `spec/subagent-delegation`，**正是本 change 写 delta 的两个能力**。准确说法是「本 change 未编辑这两份**主规格文件**，且它们的校验结果与基线逐字相同」。结论（无新增红）不变，但按你们的分支纪律，写给人审的句子不该留有可被追问的空隙。

## 4. 门禁读数

| 门禁 | 我的实测 | 判定 |
| --- | --- | --- |
| `ruff format --diff src tests` | `174 files already formatted`，退出 0 | 绿 |
| `ruff check src tests` | `All checks passed!`，退出 0 | 绿 |
| `mypy --strict src` | `Success: no issues found in 62 source files` | 绿 |
| 新增判据 + 四个相邻 seam 文件 | `47 passed`（基线）/ 变异 `1 failed, 46 passed` / 还原 `47 passed` | 绿 |
| 全量 `coverage run -m pytest -q tests` | `1697 passed, 29 skipped in 777.83s` | 绿（与声明同数） |
| 覆盖率地板 | `TOTAL 9469 535 94.35%`（声明 94.37%），`--fail-under=94` 通过 | 绿（差 0.02pp，两行抖动，均在地板之上） |

全量计数与第一轮基线自洽（`1696 + 1 = 1697`，`29 skipped` 不变）；覆盖率小数差异来自子进程型用例的时序抖动，不影响退出码。

## 5. 结论：**PASS**（具备提交人审的条件，不含 archive）

理由：
1. 上轮**必须补**的那项（重载路径 mock+model 无判据）已补成**规格—判据—变异**三段闭环：spec `config-layering` 的 SHALL 句有专属用例，用例被 M10 单向杀死，且只有它红，还原哈希回原值。
2. 上轮 3 处文档瑕疵 + 1 处措辞错位全部如实订正，且订正方式是「补原始输出 / 显式标未验证」，不是改口径。
3. `openspec validate --all --strict` 与基线**逐字相同**，本 change 自身 `--strict` valid；ruff / mypy / 全量测试 / 覆盖率地板四道全绿（`1697 passed, 29 skipped`，`94.35%`）。
4. 两处上轮判「记录后放行」的缺口未被掩盖，仍在 `mutation.md` 的「未覆盖」段里如实记着。

**提交人审前建议顺手处理（都不阻塞）**：
- 把 `mutation.md` 那句「全量里唯一红的就是上表那一条（1696 总数 − 1695 通过 = 1）」标注一下「该全量跑在 `dfbf62e` 之前，现在是 1697」，否则数字与最新门禁读数对不上。
- 观察表行 9 的 PASS 限定为「本侧 measured 部分」。
- 新判据把「revision 不变 / 一行 `rejected`」的断言挪到第一次 `team_spawn` 之前，让红点落在缺陷上。

## 6. 未验证清单（本轮）

1. **覆盖率末两位不复现**：声明 `94.37%`，我实测 `94.35%`（9469 行里差两行，来自子进程型用例的时序；`--fail-under=94` 已通过）。地板结论一致，小数请以 CI 三端 `gates` 为准。
2. 附录 B 的基线 `9fc16b5` 逐字对比仍无原始件（`raw/base-run/` 为空），文档已标未验证，我未复跑。
3. U3 的 `sessions/*.jsonl` 计数仍为 inferred（文档已标）。
4. M1–M4、M6–M9、M10 的**全量**杀伤半径未记录（不放宽存活判定：子集已杀即已杀，理由见 `mutation.md` 的单调性段，我认可）。

---

# 第一轮（`547eb54`）记录（保留原文，供追溯）

## 结论：ISSUES

- 三份文档的**实质结论与原始证据一致**，关键判据独立复现成功（M5/M9 各 `1 failed`、金丝雀 400 报文、`rebind_model` 属性 JSON、lessons 计数 15/15·259/260）。
- 一项**必须补**：`TeamPresetCatalog` 重载期「mock 下候选写 `model` 必须保持旧表」是规格 SHALL 句（`specs/config-layering/spec.md:63`）却无专属判据。
- 一项**记录后放行**：变异只对 M5/M9 跑全量，不构成存活风险（子集已红 ⇒ 全量必红）。
- 三处**文档瑕疵**：U7 事件计数（父 13 / 子 9）、两处「重跑通过」无原始日志、附录 B 无基线原始件、U3 的 0 日志为 inferred。

### 第一轮实证明细

```bash
$ sha256sum -c SHA256SUMS        # 46/46 OK（仅清单自身那行 FAILED，正常）
$ git log --oneline -1 origin/change/team-model-tiering-v2   # 56f164f（547eb54 未推送）
$ git rev-list --left-right --count origin/main...56f164f     # 0  270；9fc16b5 是祖先
$ uv run --frozen pytest -q <seam 三文件>                     # 58 passed（与文档「58 条」一致）
# M5：_prepare 只换 settings.endpoint、不换 provider
FAILED ...::test_the_member_request_body_carries_the_bound_model
       - AssertionError: assert ['deepseek-reasoner'] == ['deepseek-chat']
1 failed, 57 passed in 41.76s
# M9：with_model 返回 self → 1 failed, 57 passed；还原后 58 passed，sha 回 de9ae81a…/ba59e89f…
$ curl -x $HTTPS_PROXY ... model=deepseek-chat-canary-nope
{"error":{"message":"The supported API model names are deepseek-flash, deepseek-v4-pro, but you passed deepseek-chat-canary-nope. (request_id: 0e1cd5d6-…)"}} HTTP=400
$ uv run --frozen python rebind_check.py    # 与 real-endpoint §3 的 JSON 逐字段相同
$ uv run --frozen python scripts/check-lessons.py
lessons 校验通过：收件箱 15 条（上限 15），规则表 18 行（上限 20），11 条 enforced，退役 4 条，全文 259 行（预算 260）
```

原始证据映射：`raw/canary/sessions/{44c9f8dc,e3341244}…`、`raw/bound/sessions/{8facfec4,55e6e62a,6ea16608,ff9f87f7}…`、`raw/deadproxy/sessions/69ab4a38…`、`raw/budget/sessions/{4c8b4499,c59564af}…`、`raw/reload/{report.json,host.stderr.log}`、`raw/zero/{report.json,sessions/*}`、`raw/u3/{a,b,c}/{code.txt,err.log}`、`raw/{mutation,mutation-seam,full-baseline}.log`、`raw/rebind_check.py`。

### 第一轮判「必须补」的那条（本轮已闭合）

`specs/config-layering/spec.md:60-63` 的 SHALL 句要求「热重载候选与装配期用同一把尺，失败时保持旧表」，但当时四个 Scenario 只覆盖装配期；三个重载测试文件里 `model` 位零命中、无任何 `provider="mock"` 的 catalog 用例。返修 `dfbf62e` 补的正是这条（见本轮 §1）。
