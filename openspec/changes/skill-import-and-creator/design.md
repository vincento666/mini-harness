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

### `skill-creator` 收口

- `package_skill.py` 输出 `<skill-name>.zip`，归档根是技能目录；`.skill` 只作为历史兼容后缀，不再是交付物。
- `init_skill.py` 的 `--id` 改为可选：缺省用 `YYYYMMDD-<6 位十六进制>` 本地生成；删掉「先调用 `generate_skill_id` 工具」的说明。
- `SKILL.md` 同步：阶段 1/3/6、目录契约、完成定义里的 `.skill` 与 `generate_skill_id` 全部改正；写明 `_meta.json` 是创作器元数据、导入不强制。
- 校验器允许 mini 两个策略键，因此带 `disable-model-invocation` 的合法技能不再被误拒。
