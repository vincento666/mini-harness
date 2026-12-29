# credentials-provider：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。本 change 只动 `src/`、`tests/`、`shell/src`；不改 `turn_loop`，不加 durable 事件，不改 `protocol`。

## 1. credentials 层（seam ⑤ Provider 接口）

- [x] 1.1 新增 `credentials.py`：三层 `resolve`/`has`，优先 env > 受管文件 > `--api-key-file`/`$MINIHNS_HOME/.env`；空串按「没有」下探；键名不合法是失败结果；先红 → 转绿
- [x] 1.2 受管文件读写：`version: 1` + `refs`，扁平 YAML 子集，值用 JSON 转义；空串读/写都拒绝，纯空白写入也拒绝；未知顶层键连同缩进内容原样保留、解析时忽略；裸标量剥行尾 `#` 注释；先红 → 转绿
- [x] 1.3 安全与并发：POSIX 0600/0700、已有文件 group/other 可读即拒；`O_EXCL` 锁 5 秒超时；同目录临时文件 + `os.replace`；失败不留半份；诊断不含值；Windows 跳过 mode 检查；先红 → 转绿

## 2. `build_provider` 接入（seam ⑤）

- [x] 2.1 `build_provider` 增 `api_key_file` 入参并改用 `credentials.resolve`；缺密钥 detail 点名三层；`CREDENTIALS_UNAVAILABLE` 在开日志前返回，不建日志、不发请求；先红 → 转绿
- [x] 2.2 热更新（F4）：新会话、`POST /sessions/{id}/model`（含同模型再提交）、resume 重组、标题 provider 都用新值；**已建实例每次请求重新解析**，改文件后下一条请求即生效，解析不到就不带 `Authorization`；先红 → 转绿

## 3. CLI `--api-key-file`（seam ⑥ CLI 黑盒）

- [x] 3.1 `run`/`chat`/`serve`/`host` 加 `--api-key-file`；dotenv 解析（`NAME=VALUE`、`#`、`export`、引号）；显式路径缺失/不可读/坏格式 → 退出 2 `CREDENTIALS_UNAVAILABLE`、不建日志；先红 → 转绿
- [x] 3.2 默认 `$MINIHNS_HOME/.env` 缺失是正常；env 胜出；无任何文件时缺密钥行为与今天一致；先红 → 转绿

## 4. 宿主 provider 存储与迁移（seam ⑥）

- [x] 4.1 `providers.json` v2：记录带 `api_key_env`、不带 token；保存写凭据文件；`has_token` 只看存在性；删除只删未被引用的键；`GET /providers` 九键不变；先红 → 转绿
- [x] 4.2 v1→v2 启动期迁移：先写凭据并读回确认，再把 v1 复制成 `.bak`（0600，永久保留）并原子写 v2；同键不同 token 不迁移；失败保留 v1 并用旧 token 服务；先红 → 转绿
- [x] 4.3 失败面：凭据文件损坏/权限过宽 → 500 `CREDENTIALS_UNAVAILABLE`；写锁超时 → 500 `CREDENTIALS_WRITE_FAILED`；response 与 stderr 都不含密钥值；先红 → 转绿

## 5. 壳的 key 输入（组件 + e2e）

- [x] 5.1 `ProviderForm` 提交成功后清空 token 与 hostToken；失败保留；密码框仍 `type="password"`、`autoComplete="off"`；localStorage 与页面正文无值；先红 → 转绿

## 6. keychain（可选，F5 裁决后做）

- [x] 6.1 keychain 真实读写：Linux `secret-tool`（值只经 stdin；探测要求 PATH 命中且有 D-Bus 会话总线），读/写/删失败透明回落受管文件；macOS `security` 无 stdin 通道（写值进 argv 会违背 §8）保持 deferred，Windows 不可用；用注入 runner 测，不碰真实钥匙串；先红 → 转绿

## 7. 工具面（seam ②）

- [x] 7.1 bash 子进程环境清洗（A2 `de42df2` 增强版）：子进程继承宿主环境减去已知密钥名（预设默认名 + 受管文件键 + 这一跑的自定义 `api_key_env`，覆盖 `--api-key-env`）；其余变量原样传递；先红 → 转绿

## 8. 收尾四项

- [ ] 8.1 真实端点验收：用真实 `deepseek`/`openrouter` 端点跑通「保存 → 新会话生效」「改文件 → 切模型生效」「`--api-key-file` 生效」，结果落 `docs/verification/credentials-provider-real-endpoint.md`
- [ ] 8.2 UAT：独立代理执行并判决；场次骨架在 `docs/verification/credentials-provider-uat.md`，人专场次先问人
- [ ] 8.3 变异测试一轮：按 design §11 的变异种子逐个改坏、跑全量、记录红掉的测试，再还原；落 `docs/verification/credentials-provider-mutation.md`
- [ ] 8.4 Learning Gate：可执行 / 判断 / 一次性三类写进 `docs/lessons.md` 收件箱；没有写 `NO-PROMOTION`
