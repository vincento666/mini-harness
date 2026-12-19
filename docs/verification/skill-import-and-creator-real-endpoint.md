# skill-import-and-creator 真实端点验收

**状态**：部分通过，真实 provider 那一场 **BLOCKED**。
**日期**：2026-12-18。**环境**：Linux，Python 3.13.5，Node 22.23.4，本机 loopback。

## 结论

| 场次 | 结论 | 证据 |
|---|---|---|
| S1 真实模型识别「帮我创建一个技能」并自动加载 `skill-creator` | **BLOCKED** | 本沙箱没有 `OPENROUTER_API_KEY`（`~/.config/minihns/` 下无密钥文件，进程环境也没有）；直连 `https://openrouter.ai/api/v1/models` 返回 200，但带不了 Bearer。按仓库纪律不拿桩冒充真实模型。 |
| S2 内核回路里 `skill` 工具加载内置 `skill-creator`，产物可校验、可导入 | **PASS（本机 OpenAI 兼容桩）** | 下文的会话日志、终端输出、截图；桩是脚本化模型，**只证明产品路径成立，不证明模型会自己识别触发**。 |
| S3 产物通过同一套校验并导入成功 | **PASS** | `quick_validate.py` → `Skill is valid`；`package_skill.py` → `demo-live.zip`；设置页导入 → `已安装「demo-live」到用户级`。 |

> 未验证项：真实模型在自然语言下是否稳定触发 `skill-creator`。需要一次带 `OPENROUTER_API_KEY` 的补跑；补跑命令与判据见文末。

## S2/S3 取证

### 命令

```bash
# 桩：按工具结果数量驱动脚本化回合（第 0 轮加载 skill-creator，随后 init -> read -> write -> validate -> package）
node /tmp/skill-stub.mjs 19432 <内置 scripts 目录> .venv/bin/python /tmp/skill-live/ws

# 真实 harness（minihns run），端点指向本机桩
STUB_KEY=stub .venv/bin/minihns run -p "帮我创建一个技能：一句话做演示" \
  --provider openai --base-url http://127.0.0.1:19432/v1 --model stub-model \
  --api-key-env STUB_KEY --max-steps 12 --yes \
  --workspace /tmp/skill-live/ws --session-dir /tmp/skill-live/sessions
```

终端输出（退出码 0）：

```text
工作区 /tmp/skill-live/ws
f28da16dad094e90af328982558935e4
```

会话日志（`session/f28da16dad094e90af328982558935e4.jsonl`，52 行）关键序列：

```text
session/start skills: ['skill-creator']
tool/call  skill   {"name":"skill-creator"}
tool/result         <skill_content name="skill-creator"> … </skill_content>
tool/call  bash    init_skill.py "Demo Live" --path …
tool/result         Note: generated skill id '20261218-9cce58' / OK: created skill at …/demo-live
tool/call  read    /tmp/skill-live/ws/demo-live/SKILL.md
tool/call  write   /tmp/skill-live/ws/demo-live/SKILL.md
tool/result         写了 demo-live/SKILL.md（171 个字符）
tool/call  bash    quick_validate.py …/demo-live
tool/result         退出码 0 / Skill is valid
tool/call  bash    package_skill.py …/demo-live …/dist
tool/result         退出码 0 / OK: packaged skill at /tmp/skill-live/ws/dist/demo-live.zip（标准 zip，归档根是技能目录）
```

产物：`/tmp/skill-live/ws/dist/demo-live.zip`；归档根 `demo-live/`，含 `SKILL.md` 与 `_meta.json`。

### 导入与截图

真实 host + `minihns web` + 构建产物，设置页选文件导入上面这个 zip：

```text
notice: 已安装「demo-live」到用户级
layer: 用户
```

`GET /api/skills` 返回的 `demo-live`：`layer == "user"`、`source` 指向 `$MINIHNS_HOME/skills/demo-live/SKILL.md`。

截图：[06-creator-install.png](skill-import-and-creator/06-creator-install.png)。

面板与导入的其余截图（`E2E_EVIDENCE=1 npx playwright test e2e/skill-import.spec.ts` 生成）：

- `01-skills-panel.png`：单句说明、默认用户级、导入按钮与技能列表
- `02-import-user.png`：`.skill` 落到用户级
- `03-import-project.png`：`.zip` 落到项目级
- `04-import-rejected.png`：三个负例的可操作提示
- `05-import-conflict.png`：同名跨层冲突确认框（取消/覆盖）

## 补跑真实模型（拿到密钥后）

```bash
set -a && . ~/.config/minihns/openrouter.env && set +a
uv run minihns run -p "帮我创建一个技能：……" --provider openrouter \
  --max-steps 20 --yes --workspace .tmp/verify/skill-import-and-creator/ws \
  --session-dir .tmp/verify/skill-import-and-creator/sessions
```

判据：
1. 日志里出现 `tool/call name=skill args.name=skill-creator`，且它在任何 `write` / `bash` 之前；
2. 产物是 `<name>.zip`，`quick_validate.py` 退出码 0；
3. 把产物经设置页导入返回 201，`layer` 与所选层级一致。

三项任一不满足，本场仍记 BLOCKED / FAIL，不得用桩结果替代。
