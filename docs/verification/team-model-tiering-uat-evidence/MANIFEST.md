# UAT 证据清单（team-model-tiering）

| 文件 | 用途 |
| --- | --- |
| `u3/u3-internal-code.pytest.txt` | U3 内部码 CONFIG_INVALID_VALUE 的判据运行 |
| `u5/u5a.config.toml` | U5 成员自熔断（父未烧穿） 的配置 |
| `u5/u5a.parent.jsonl.gz` | 成员自熔断（父未烧穿）·parent 会话日志（553793 B，解压后 sha256 5b175653822effdb6e86bcec62b5dc2c493af95ae2f0c64be264919b772410c1） |
| `u5/u5a.member.jsonl.gz` | 成员自熔断（父未烧穿）·member 会话日志（670832 B，解压后 sha256 68f2e9ecd4c33a485757d501a6e5d5dce0cf5ca9a22460285f13d9d7787bcb94） |
| `u5/u5a.command.txt` | 成员自熔断（父未烧穿） 的复跑命令与提示词 |
| `u5/u5a.summary.json.txt` | 成员自熔断（父未烧穿） 的会话字段汇总（models/用量/turn/end/tool/result） |
| `u5/u5b.config.toml` | U5 父先熔断（取消传播到成员） 的配置 |
| `u5/u5b.member.jsonl.gz` | 父先熔断（取消传播到成员）·member 会话日志（32014 B，解压后 sha256 79d69e1e2693e0cfbf0c20b1ab7091b33fcbb630198a059cb96eeb22e45ebf12） |
| `u5/u5b.parent.jsonl.gz` | 父先熔断（取消传播到成员）·parent 会话日志（56739 B，解压后 sha256 a243c32c3072f128129e08061531be42f83f2f17853460f9dbc0692207677bba） |
| `u5/u5b.command.txt` | 父先熔断（取消传播到成员） 的复跑命令与提示词 |
| `u5/u5b.summary.json.txt` | 父先熔断（取消传播到成员） 的会话字段汇总（models/用量/turn/end/tool/result） |
| `u6/u6.team-on.config.toml` | U6 本分支 team 开（只开 Team，不写成员 model）的配置 |
| `u6/u6.team-off.config.toml` | U6 本分支 team 关（无 [team] 段）的配置 |
| `u6/u6.u6base.health.json` | U6 基线 d8cbbade 的 /health 原文 |
| `u6/u6.u6base.parent.jsonl.gz` | 基线 d8cbbade·parent 会话日志（137949 B，解压后 sha256 bd56c27fbb7f5ad31bf66f717aae8a7924096c839bde1e2d41b74736b36a46da） |
| `u6/u6.u6base.child.jsonl.gz` | 基线 d8cbbade·child 会话日志（50319 B，解压后 sha256 781312eeeb9974b5e711dce16bd7b82876adecb4586a032d48bc23656d8dfa93） |
| `u6/u6.u6off.health.json` | U6 本分支 team 关 的 /health 原文 |
| `u6/u6.u6off.child.jsonl.gz` | 本分支 team 关·child 会话日志（50172 B，解压后 sha256 b731e473a12b2da6a275a3bed54c93865005cbf1e0f6764ea12af1237b5411f0） |
| `u6/u6.u6off.parent.jsonl.gz` | 本分支 team 关·parent 会话日志（149337 B，解压后 sha256 e8b6bb1d6e32ef18f264fa3cf1c23ad7fc4a6d54a5ee0efd0c953f850eda084b） |
| `u6/u6.u6on.health.json` | U6 本分支 team 开 的 /health 原文 |
| `u6/u6.u6on.child.jsonl.gz` | 本分支 team 开·child 会话日志（52400 B，解压后 sha256 8893e2eb1fd37351d245cabae6248aaaeb307e13259cd79a81a179fafc368241） |
| `u6/u6.u6on.parent.jsonl.gz` | 本分支 team 开·parent 会话日志（168980 B，解压后 sha256 6f8dadd0439569136c978be0c4431ba6abdc836b6a75c43cb87aa50084ae198f） |
| `u6/u6.compare.json.txt` | U6 三态并排对比（工具表 / receipt 八键 / 事件类型 / stop_reason） |
| `u6/u6.event-vocabulary.txt` | U6 事件词表快照 + model/selected 无命中 |
