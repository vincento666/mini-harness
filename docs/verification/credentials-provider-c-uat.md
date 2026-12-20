# credentials-provider-c：UAT 场次（骨架）

> 独立代理执行并独立判决；关键场次先问人。本切片只碰壳，场次需在真实 host（A2 或 B 合入后）上跑。本文件当前只立骨架，未执行。

## 场次

| 场次 | 操作 | 观察 | 原始证据 | 判决 |
| --- | --- | --- | --- | --- |
| C-U1 | 启动引导首次填入 API Key 并保存成功 | 进入模型步骤；返回/重开表单时密码框为空，不出现刚输入的 key | 待填 | 待跑 |
| C-U2 | 设置里编辑已有 provider | 列表显示「已保存密钥」；编辑态密码框为空、占位为「已保存密钥，留空则继续使用」 | 待填 | 待跑 |
| C-U3 | 让宿主返回回显 key 的错误 detail | 页面显示 detail，key 出现处为 `***` | 待填 | 待跑 |
| C-U4 | 保存后查看 DevTools | `localStorage` / `sessionStorage` / 页面正文 / 控制台都没有该 key | 待填 | 待跑 |

## 未跑项与环境限制

- 真实端点、UAT、变异、Learning Gate 均未跑：本切片只交壳侧代码与规格，随父 change / B 合入后收尾。
- 本环境 `openspec` CLI 不可用（`uv run openspec` 解析失败），`openspec validate --strict` 未执行。

## Attention

- 未做独立证据审计；上表全部为「待跑」，不得当作通过。
