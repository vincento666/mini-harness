# skill-import-and-creator：技能导入闭环与创建器收口

> 基线：`integration/nightly-2026-12-18` @ `1ad74894`；分支 `change/skill-import-and-creator`。
> 现状与证据见 `eval/skill-mgmt-2026-12-18` 分支的 `docs/review/skill-management-eval-2026-12-18.md`（P0-1 / P0-3 / P1-1 / P1-3 与 M9）。

## 做什么

1. **设置页说明压成一句话**：替换技能面板里那段讲两级目录、优先级与内置层强弱的长说明；新文案面向用户，只说明「导入会自动安装到所选层级，也可以手动放目录后重新扫描」，不出现内部路径与优先级细节。
2. **导入自动安装 + 层级选择**：把「填宿主绝对路径」换成浏览器文件选择；选完文件直接上传字节，宿主复制到目标目录。提供「用户级 / 项目级」二选一，默认用户级。
3. **按 ZIP 字节识别**：导入只看 ZIP magic bytes，不看扩展名。行业事实标准是「目录 + `SKILL.md`」，压缩包只是外壳；`.skill` 作为兼容别名仍可导入，但不再是产物格式。
4. **根级 `SKILL.md` 自动包一层**：包内根级直接是 `SKILL.md`（Claude API 形态）时，落盘自动包成 `<name>/`，不与根级散文件混写。
5. **准入校验**：导入复用内置 `skill-creator` 的校验规则（`SKILL.md` 存在、frontmatter 合法、`name` 合规），并允许 mini 自己的 `user-invocable` / `disable-model-invocation` 两个策略键；`_meta.json` 变为可选。拒绝时给可操作的中文提示，不带 `INVALID_ARGUMENT:` 这类内部码。
6. **同名跨层冲突显式确认**：目标名字已存在于任一层时返回冲突，界面必须让用户选「覆盖」或「取消」；取消后列表不新增重复行，覆盖则在所选层级安装并清掉其它层同名副本。
7. **`skill-creator` 端到端**：产物改为 `<name>.zip`（归档根是技能目录），修掉对不存在的 `generate_skill_id` 工具的依赖，保证产物通过第 5 条同一套校验、可直接导入。

## 不做什么

- 不加编辑 / 删除 UI，不做远程技能市场，不做搜索 / 分组 / 内置只读标识。
- 不改技能发现优先级与四级根规则，不改 `turn_loop`、wire 协议（`protocol` 仍 `1`）。
- 不引入 PyYAML 等新依赖：frontmatter 仍用仓库既有的 `key: value` 子集解析。
- 不做 `.skill` 与 `.zip` 的互转：它们字节相同，`package_skill.py` 只改输出文件名。
- 不改 CLI `/skills` 的 `rank` 输出与 `/` 菜单的 8 条上限（属另一组缺口）。

## DSH 对照

- **无 DSH 对照**：DSH 一手资料里没有「技能包导入 UI」与「层级选择」这层产品面；本 change 的判据来自 `docs/review/skill-management-eval-2026-12-18.md` 的 P0/P1 与 M9。
- **有对照的部分**：`SKILL.md` + 目录是 DSH 与主流 harness 共有的技能形状；mini 的发现规则（四级根、kebab-case、两个策略键）不变，本 change 只加「把包安全地放到某一层」的写入口。
- **压缩包格式**：`package_skill.py` 用标准 zip，`.skill` 只是改后缀（用户 2026-12-18 调研结论）；因此产物改为 `.zip`，导入按字节识别后 `.skill` 与 `.zip` 走同一条路径。

## 风险与代价

- **覆盖是破坏性动作**：覆盖同名会删掉其它层里的同名副本（目录式或扁平 `.md`），以保证新包真的生效；对话框必须把「会替换哪一层」写清楚，取消必须零写入。
- **内置层不可覆盖**：与 `skill-creator` 同名的导入一律拒绝，避免动只读包内目录。
- **上传面**：导入从「读宿主路径」变成「接收字节」，接入既有鉴权、来源栅栏与限流；体量上限沿用 8 MiB，用 `iter_chunked` 自读以绕开 1 MiB 的通用请求上限（与附件上传同法）。
- **解压安全**：仍拒绝绝对路径、`..`、符号链接、超 4 MiB 解压体量与超 200 个文件；根级形态额外要求路径至少一段且不含空段。
- **校验严格度**：导入比发现更严（frontmatter 允许键白名单、描述长度与尖括号），拒绝的包在发现层未必非法；这是「创作器同一套规则」的代价，提示里给出下一步。

## 验收（三半）

mock 门禁（pytest + 覆盖率 + `mypy --strict` + ruff、tsc + build + vitest + playwright）、真实端点上从一句「帮我创建一个技能……」走完创建 → 校验 → 打包 → 导入、UAT 由独立代理跑并判决（场次见 `docs/verification/skill-import-and-creator-uat.md`）。三半全过才算验收；本 change 先不合入 `main`，等独立验收。
