# skill-import-and-creator design

## 形状

### 校验模块（新）

`src/mini_harness/skill_package.py` 是唯一规则源，形状是「返回问题列表，不抛异常」：

```python
@dataclass(frozen=True)
class PackageIssue:
    code: str      # MISSING_SKILL_MD / BAD_FRONTMATTER / BAD_NAME / ...
    message: str   # 面向用户的中文，含下一步

def check_skill_text(text: str, directory_name: str) -> list[PackageIssue]
def check_meta_json(raw: bytes) -> list[PackageIssue]
def check_skill_directory(root: Path) -> list[PackageIssue]
```

- 允许的 frontmatter 键：`name`、`description`、`license`、`allowed-tools`、`metadata`、`compatibility`、`user-invocable`、`disable-model-invocation`。
- `name`：非空、kebab-case（复用 `skills.KEBAB_CASE`）、≤ 64；包内目录名必须等于 `name`。
- `description`：非空、≤ 1024、不含尖括号。
- 两个策略键出现时只接受宽松布尔（`true/false/yes/no/on/off/1/0`）。
- `_meta.json` 可选；存在时必须是 JSON 对象且含非空 `id` 与语义化 `version`。
- frontmatter 解析沿用 `quick_validate.py` 的 `key: value` 子集（支持缩进续行），**不引入 PyYAML**。

内置 `skill-creator/scripts/quick_validate.py` 改成薄包装：`validate_skill(path) -> (bool, first_message)`，
规则全部委托给 `skill_package`。这样「导入拒绝的包」与「创作器自己拒绝的包」是同一套判据。

### 宿主导入端点

`POST /skills/import` 的请求体从 JSON `{path}` 改为**裸字节上传**，与 `POST /sessions/{id}/attachments` 同形：

| 项 | 值 |
|---|---|
| 体 | 压缩包字节，最大 `SKILL_IMPORT_MAX_BYTES`（8 MiB），用 `iter_chunked` 自读 |
| 头 | `X-Skill-Layer: user \| project`（缺省 `user`）、`X-Skill-Overwrite: true \| false`（缺省 false） |
| 识别 | **不看扩展名**；用 `zipfile` 解析请求体（校验本地文件头/EOCD），能打开即按 zip 处理，打不开回 400；`.skill` 与 `.zip` 同路 |
| 成功 | `201 {"skill": {...}}`，`skill.layer` 是实际落位层 |
| 冲突 | `409 {"error":{"code":"SKILL_EXISTS","detail":"…"}}`，`detail` 写明同名技能在哪一层 |
| 其它失败 | `400 INVALID_ARGUMENT`（结构 / 校验）、`413 SKILL_TOO_LARGE` |

为什么改请求体：路径导入要求宿主本机绝对路径，浏览器用户与远端宿主做不到（P0-3）。
技能端点不在 `host-protocol` 的冻结端点清单里（`protocol: 1` 不受影响），因此这是一次端点内契约调整，不是协议破坏。

### 包形状与落盘

1. **单顶层目录**：所有成员路径 ≥ 2 段且同一个顶层目录；顶层名 SHALL 等于 frontmatter `name`。落盘到 `<target>/<name>/…`。
2. **根级 `SKILL.md`**：成员路径 ≥ 1 段且根上直接有 `SKILL.md`（Claude API 形态）。名字取自 frontmatter，落盘自动包一层 `<target>/<name>/…`；其余条目原样放进该目录。
3. 解压安全不变：拒绝绝对路径、`..`、空段、符号链接，解压后 > 4 MiB 或 > 200 个文件即拒绝。
4. 目标目录：`user` → `$MINIHNS_HOME/skills/<name>`；`project` → 宿主默认 workspace 的 `.mini-harness/skills/<name>`。
5. 落盘顺序：先把新内容完整写进 `<target>.tmp-<random>` → 再把同名旧副本挪进各层根下的隐藏备份容器 → 最后 `os.replace` 成目标目录。任何一步失败都按备份还原并删临时目录；成功后才清备份，写失败不留半成品、也不丢已有技能。

### 同名冲突与覆盖

- **冲突检测**：目标名字已出现在 `discover_skills` 的任一胜出层，或目标目录已存在。
- **不覆盖**（缺省）：零写入，回 409。界面弹确认框，「取消」即保持不变。
- **覆盖**：在**所选层级**安装，并清掉其它层的同名副本（目录式 `<root>/<name>/` 或扁平 `<root>/<name>.md`），保证新包真的生效且列表只有一份。清理是「先备份、后删除」：旧副本挪进 `<root>/.skill-import-backup-<suffix>/`，替换失败时逐份还原；备份容器不是技能目录，不会被发现扫描当成同名技能。
- **内置层**：同名目标是 `bundled` 时拒绝覆盖（只读包内目录），提示换名。
- 覆盖是显式选择后的破坏性动作，对话框文案必须点名「会替换哪一层」。

### 壳侧

`SkillsSettings.tsx`：

- 说明段替换成单句 `data-testid="skills-desc"`（≤ 60 字，无 `/`、`~`、层名、优先级）。
- 导入区：`<input type="file" accept=".zip,.skill" hidden>` + 「选择技能包」按钮 + 层级 `<select data-testid="skill-import-layer">`（`user` 默认 / `project`）。
- 选择文件后直接 `POST` 裸字节，不读 base64、不做前端解压。
- 结果三态：成功 → 提示「已安装「x」到用户级/项目级」并 `GET /skills` 刷新；冲突 → `Dialog`（`skill-conflict`）让用户选覆盖或取消；失败 → `skill-import-error` 显示用户文案。
- 错误文案映射放在 store：只把 `ApiError.code` 当作分支键，展示层不用 `code: detail`。已知码（`SKILL_TOO_LARGE`、`SKILL_EXISTS`）映射到固定话术，其余用宿主 `detail`（宿主 `detail` 本身是中文、无内部路径）。

### `skill-creator` 收口

- `package_skill.py` 输出 `<skill-name>.zip`，归档根是技能目录；`.skill` 只作为历史兼容后缀，不再是交付物。
- `init_skill.py` 的 `--id` 改为可选：缺省用 `YYYYMMDD-<6 位十六进制>` 本地生成；删掉「先调用 `generate_skill_id` 工具」的说明。
- `SKILL.md` 同步：阶段 1/3/6、目录契约、完成定义里的 `.skill` 与 `generate_skill_id` 全部改正；写明 `_meta.json` 是创作器元数据、导入不强制。
- 校验器允许 mini 两个策略键，因此带 `disable-model-invocation` 的合法技能不再被误拒。

## 机制

1. 用户点「选择技能包」→ 浏览器把字节交给壳 → 壳带 `X-Skill-Layer` / `X-Skill-Overwrite` 发 `POST /skills/import`。
2. 宿主先判 bytes 与 zip 结构，再跑 `skill_package` 校验，再判冲突；全部通过才写盘。
3. 写盘用临时目录 + `os.replace`；随后重新发现一次，确认胜出者就是刚写的路径，否则回滚并报错。
4. 壳拿到 201 后重拉 `GET /skills`，列表以宿主发现结果为准（不再本地追加），从根上消掉重复行。
5. 冲突时壳弹框；用户点「覆盖」→ 同一请求带 `overwrite: true` 重发；点「取消」→ 请求结束，列表不变。

## 语义边界

- `layer` 缺省 = `user`；未知值 400。
- `overwrite` 缺省 = false；只认 `true`/`1`（大小写不敏感）。
- 包内 `SKILL.md` 不是 UTF-8 → 400，提示重新保存为 UTF-8。
- 同名但大小写不同（`Demo` vs `demo`）不合并：`name` 校验只接受小写，`Demo` 在校验阶段就被拒。
- 导入后禁用名单不清理：同名覆盖沿用既有 `skills.json`；本 change 不改开关语义（删除后残留是另一条 P1）。
- 设置页说明只讲「导入会装到所选层级」与「手动放目录后重新扫描」，不承诺目录路径与优先级。

## seam 与测试策略

| 层 | 判据位置 |
|---|---|
| ③ 文件工具契约之外的包校验 | `tests/test_skill_package.py`（纯函数：三负例、策略键、根级/目录形态、`_meta.json` 可选） |
| ⑥ CLI 黑盒 | `tests/test_cli_host_skills.py`（真实 host 子进程：`.zip`/`.skill`、两层落位、三负例、冲突/覆盖/取消、8 MiB 上限） |
| 壳单测 | `shell/tests/components/SkillsSettings.test.tsx`（默认用户级、POST 头与体、冲突框、取消零写入、成功后重拉、文案无内部码） |
| 壳 E2E | `shell/e2e/skill-import.spec.ts`（真实 host + 构建产物：说明单句、两层导入、冲突取消无重复行、错误文案） |

覆盖率：新模块计入 `src` 分母，纯函数判据覆盖每条问题分支；导入端点沿用 `test_cli_host_skills.py` 的真实子进程。

## 顺序与依赖

1. `skill_package` 纯函数 + 单测（红 → 绿）。
2. `skill-creator` 脚本切到同一规则、产物改 `.zip`、`init_skill` 去掉 `generate_skill_id`。
3. 宿主端点上传统一（`.zip` / `.skill` / 根级形态 / 层级 / 冲突）。
4. 壳 store + 组件 + vitest。
5. E2E + 真实端点 + UAT + 变异。
