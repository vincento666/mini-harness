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
