## 提示词面（recording 端点，cl100k）

| 级 | 场景 | 臂 | 工具数 | tools tok | system tok | 契约字节 | goal 政策 | title/default/nullable | 正文整份注入 |
|---|---|---|---|---|---|---|---|---|---|
| A0 | empty | default | 16 | 3443 | 732 | 0 | v3 | 69/21/14 | False |
| A0 | big_contract | default | 16 | 3443 | 732 | 5175 | v3 | 69/21/14 | True |
| A1 | empty | default | 16 | 2598 | 685 | 0 | v3 | 0/0/0 | False |
| A1 | big_contract | default | 16 | 2598 | 685 | 5175 | v3 | 0/0/0 | True |
| A2 | empty | default | 16 | 2547 | 438 | 0 | v4 | 0/0/0 | False |
| A2 | big_contract | default | 16 | 2547 | 438 | 5175 | v4 | 0/0/0 | True |
| A3 | empty | default | 16 | 2547 | 438 | 0 | v4 | 0/0/0 | False |
| A3 | big_contract | default | 16 | 2547 | 438 | 5175 | v4 | 0/0/0 | True |
| A3 | empty | core | 7 | 758 | 438 | 0 | v4 | 0/0/0 | False |
| A4 | empty | default | 16 | 2547 | 438 | 0 | v4 | 0/0/0 | False |
| A4 | big_contract | default | 16 | 2547 | 438 | 686 | v4 | 0/0/0 | False |
| A4 | empty | core | 7 | 758 | 438 | 0 | v4 | 0/0/0 | False |

## mock 判据自检（fixture 驱动，不是成功率）

| 级 | 臂 | good 符合预期 | good 样本 | bad 被抓 | bad 样本 |
|---|---|---|---|---|---|
| A0 | default | 8 | 8 | 8 | 8 |
| A1 | default | 8 | 8 | 8 | 8 |
| A2 | default | 8 | 8 | 8 | 8 |
| A3 | default | 8 | 8 | 8 | 8 |
| A4 | default | 8 | 8 | 8 | 8 |
| A3 | core | 8 | 8 | 8 | 8 |
| A4 | core | 8 | 8 | 8 | 8 |

## P2 能力损失（mock）

| 级 | 臂 | 用例 | 任务成功 | 选对率 | 未知工具 |
|---|---|---|---|---|---|
| A0 | default | p2-subagent-delegation | True | 1.0 | 0 |
| A0 | default | p2-todo-plan | True | 1.0 | 0 |
| A1 | default | p2-subagent-delegation | True | 1.0 | 0 |
| A1 | default | p2-todo-plan | True | 1.0 | 0 |
| A2 | default | p2-subagent-delegation | True | 1.0 | 0 |
| A2 | default | p2-todo-plan | True | 1.0 | 0 |
| A3 | default | p2-subagent-delegation | True | 1.0 | 0 |
| A3 | default | p2-todo-plan | True | 1.0 | 0 |
| A3 | core | p2-subagent-delegation | True | 0.5 | 1 |
| A3 | core | p2-todo-plan | True | 0.667 | 1 |
| A4 | default | p2-subagent-delegation | True | 1.0 | 0 |
| A4 | default | p2-todo-plan | True | 1.0 | 0 |
| A4 | core | p2-subagent-delegation | True | 0.5 | 1 |
| A4 | core | p2-todo-plan | True | 0.667 | 1 |

## 现有 18 任务 mock 回归

_无数据_

## 真实模型判据（default 臂）

| 级 | 样本 | 任务成功 | 95% CI | 工具选择 | 参数合法 | 指令遵循 | 95% CI | 平均步数 | 无效步率 |
|---|---|---|---|---|---|---|---|---|---|
| A0 | 16 | 0.875 | [64%, 97%] | 0.9375 | 1.0 | 0.5 | [28%, 72%] | 3.4375 | 0.046875 |
| A1 | 16 | 0.875 | [64%, 97%] | 0.90625 | 1.0 | 0.4375 | [23%, 67%] | 3.625 | 0.049 |
| A2 | 16 | 0.875 | [64%, 97%] | 0.8958125 | 1.0 | 0.5 | [28%, 72%] | 3.5625 | 0.017875 |
| A3 | 16 | 0.8125 | [57%, 93%] | 0.8020625 | 1.0 | 0.4375 | [23%, 67%] | 3.1875 | 0.0416875 |
| A4 | 16 | 0.875 | [64%, 97%] | 0.8958125 | 1.0 | 0.75 | [51%, 90%] | 3.5625 | 0.0401875 |
