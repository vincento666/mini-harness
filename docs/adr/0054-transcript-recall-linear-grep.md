---
status: accepted
---

# 会话流水召回用线性扫描，默认关闭，项目锚取发现根

`recall` 不建索引：每次调用按 mtime 倒序线性扫描当前 `session_dir` 的 JSONL，只认同 `session/start.project_root`（发现根 = 启动目录，不是 git root）的会话，排除当前会话，先对整条正文脱敏再取 200 码点片段；默认由 `[memory] recall = false` 关闭，关闭时工具不进工具表。对照 DSH 的 `dsh-session-query-sqlite`（FTS5、`searchSessions` / `searchEvents`、`defaultLimit` 20 / `maxLimit` 100 / `snippetChars` 240、出厂 `openAt: never`、明写无调用方授权），mini 保留「默认关闭 + 后端只回命中 + 工具层强制项目边界」，简化掉 FTS5 索引、相关性排序、分页游标与投影三态过滤。

代价：日志份数多时线性扫描更慢；没有相关性排序与分页；不按 `current` / `shadowed` / `log-only` 过滤；没有运行期「搜索被禁用」错误码（关闭时工具根本不存在）；项目边界沿记忆与契约的发现根，同一父目录启动的多次会话共享边界。触发条件：会话目录超过 200 份、真实召回质量不足、或需要投影过滤/运行期开关时，另立 change 加索引或分页，不在本 change 内做。
