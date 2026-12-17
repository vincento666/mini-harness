# composer-attachments-vision：tasks

> 本 change 目前只到 propose；下列任务在 P1（内核授权）拍板前不勾选、不开工。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。

## 1. C1 上传与落盘（seam ⑥ 与 ④）

- [ ] 1.1 `POST /sessions/{id}/attachments`：裸字节 + `X-Attachment-Name` → `201 {id,name,mime,bytes}`；`id` 等于独立算出的 sha256（先红：现在路由不存在，route-missing 404；转绿）
- [ ] 1.2 同一端点的失败路径：名称缺失/非法 400、非图片非文本 415、超 20 MiB 413（且存储目录不新增文件）、会话不存在 404（先红：错误码不存在；转绿）
- [ ] 1.3 内容寻址存储：相同字节第二次上传返回同一 `id` 且只落一份；文件权限 0600；不提供任何 GET/下载路由（先红：存储模块不存在；转绿）
- [ ] 1.4 `POST /sessions/{id}/messages` 接受 `attachments: [id]`：空文本 + 附件可发送、未知 id 400、超过 4 个 400、落盘 `user/message.payload.attachments` 逐字段等于上传响应（先红：现有实现只认非空 `content`；转绿）
- [ ] 1.5 队列携带附件：轮进行中发送带附件的第二条，出队后的 `user/message` 仍带同一 `attachments`（先红：`queue: deque[str]` 丢附件；转绿）
- [ ] 1.6 `fold` 与 `snapshot`：`Message.attachments` 从 payload 折叠；缺键的旧记录折叠为空表且不报错；`?snapshot=1` 的 `messages[*].attachments` 与日志一致（先红：`Message` 没有该字段；转绿）
- [ ] 1.7 `tests/test_cli_host_protocol_surface.py` 的 `FROZEN_ROUTES` 加 `/attachments`：route-missing、401、错方法 405 三条判据（先红：清单外路径按 404 断言会红；转绿）

## 2. C2 视觉与 wire（seam ⑤、① 与 ⑥）

- [ ] 2.1 provider 档案 `vision`：`providers.json` 缺键按 `false`、`POST /providers` 非布尔 400、`GET /providers` 回显、写回补齐（先红：未知字段被丢弃；转绿）
- [ ] 2.2 装配链路：`provider_id` → `vision` → `AssemblyRequest` / `SessionSettings` / `session/start.payload.vision`，resume 从日志恢复（先红：`vision` 不落 payload；转绿）
- [ ] 2.3 会话内切换：`POST /sessions/{id}/model` 接受 `vision`，下一轮生效、`model/request.payload.vision` 记该轮值（先红：键集拒绝 `vision`；转绿）
- [ ] 2.4 wire——开启视觉：图片附件进 `content` 数组，`image_url.url` 以 `data:<mime>;base64,` 开头，文本在前（先红：`_wire_messages` 只产出字符串；转绿）
- [ ] 2.5 wire——关闭视觉：同一消息的请求体仍是字符串，含稳定占位行且不含 `base64`；字节不可读时占位原因变化但不失败（先红：现在没有占位概念；转绿）
- [ ] 2.6 文本附件内联：≤32 KiB 且合计 ≤64 KiB 时作为 `--- 附件 <name> ---` 块进文本；超限转占位（先红：附件被整段忽略；转绿）
- [ ] 2.7 预算：图片按常量（1024/张）计入 `estimate_tokens`，4 张使估算值 +4096；不改变纯文本消息的估算（先红：图片对估算为 0；转绿）

## 3. C3 壳（seam ⑥ E2E 与组件测试）

- [ ] 3.1 `core/attachments.ts`：字节格式化（`6.2 KB`）、`accept` 类型判定、请求体拼装、客户端上限判定为纯函数（先红：文件不存在；转绿）
- [ ] 3.2 Composer 选择上传：`composer-file-input` 选中即上传，标签按参考图显示图标 + 文件名 + `PNG · 6.2 KB`，上传中/失败态可区分，失败标签可移除（先红：现在只显示文件名且标注「不上传」；转绿）
- [ ] 3.3 Composer 拖拽：拖到 `composer-card` 有可见落区反馈，松手即上传；拖入不支持的类型给出可读原因（先红：无 drag 处理；转绿）
- [ ] 3.4 发送门槛：有成功附件时允许空文本发送，请求体带 `attachments`；`202` 清空标签，`409` 保留标签与文本；未开视觉的 provider 收到图片时禁用发送并显示 `composer-attachment-hint`（先红：发送只接受非空文本；转绿）
- [ ] 3.5 投影：用户气泡里的附件标签来自 `user/message.payload.attachments`（含 `snapshot` 基线），重放与切换会话后不丢（先红：transcript 忽略该字段；转绿）
- [ ] 3.6 设置：`ProviderForm` 增加「视觉」勾选（`provider-vision`）并随 `/providers` 保存；列表行可见该状态（先红：表单无此字段；转绿）
- [ ] 3.7 E2E：真实 host + 真实视觉模型——选图 → 标签 → 发送 → 模型描述图片内容；真实非视觉模型——发送前被拦截；旧宿主（无端点）→ 显示「宿主不支持附件上传」（先红：E2E 不存在；转绿）

## 4. 文档与判据（与实现同一 change）

- [ ] 4.1 `docs/prd-web-shell.md` §3.3「composer：`+` 附件上传」由「不抄（v1）」改为本 change 的口径，并补 F5 交互细则
- [ ] 4.2 新增 ADR（下一个编号）：附件字节存旁路内容寻址存储、日志只留定位符；同时记录「视觉能力=人工声明」与「不做图片 offload」的代价
- [ ] 4.3 `docs/prd-web-shell.md` / `openspec/specs/*` 的三方对读：规格清单 ↔ 测试清单 ↔ 路由注册一致

## 5. 门禁

- [ ] 5.1 `uv run ruff format --diff src tests`、`uv run ruff check src tests`、`uv run mypy --strict src` 退出码 0
- [ ] 5.2 `uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94 --show-missing` 全绿
- [ ] 5.3 `cd shell && npm run test && npm run typecheck` 全绿；`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 全绿
- [ ] 5.4 `openspec validate composer-attachments-vision --strict` 通过；真实 host `/health` 的 `protocol` 仍为 `1`

## 6. 收尾（change 末尾固定）

- [ ] 6.1 契约与对齐复核（六项检查 + DSH 十项）：`docs/verification/composer-attachments-vision-dsh-review.md`
- [ ] 6.2 真实端点验收：`docs/verification/composer-attachments-vision-real-endpoint.md`（视觉模型认图 + 非视觉模型占位 + 超限 413）
- [ ] 6.3 UAT 验收：独立代理跑与独立判决，场次手册 `docs/verification/composer-attachments-vision-uat.md`；需要人眼/人的场次先问人
- [ ] 6.4 变异测试一轮：`docs/verification/composer-attachments-vision-mutation.md`（候选：sha256 换成随机 id、去掉 magic 判定、占位行不写原因、`vision` 忽略、预算常量归零）
- [ ] 6.5 Learning Gate：`docs/lessons.md` 收件箱分类（可执行/判断/一次性），没有就写 `NO-PROMOTION`
