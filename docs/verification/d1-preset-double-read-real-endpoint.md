# D1 preset 双读：真实端点记录（收尾证据，不是产品代码）

状态：**BLOCKED**——本 sandbox 没有 provider 凭据（`DEEPSEEK_API_KEY` 未提供），按要求不伪造 PASS。

恢复路径（凭据就位后 10 分钟可跑）：配置两表并存——`[team.presets.explorer] model = "deepseek-chat"`、`[subagent.presets.legacy] tools = ["read"]`、`[subagent] allowed_presets = ["explorer", "legacy"]`；根会话 `--provider deepseek --model deepseek-reasoner`，各派一个 `explorer` 与 `legacy` 成员。

观察项（按此判，不看自述）：① 两个成员都能派生；② `explorer` 的 `model/request.model` 是 `deepseek-chat`；③ `legacy` 继承 `deepseek-reasoner`；④ stderr 有 `config.preset_deprecated` 与 `config.preset_conflict` 各一行；⑤ 会话日志里 `config.preset` 出现 0 次。

不通过不得归档；端点只给一个模型时保持 BLOCKED 并更新本节。
