# Tasks: run 流式与首 token durable 指标

## 0. 决策与契约

- [x] 0.1 记录 ADR-0049：首 token 作为 durable 字段，不落 delta；run 流式 opt-in
- [x] 0.2 写验证契约：默认 run 不变、`--stream` 可测、first_token 可复算、无 delta 落盘

## 1. 实现

- [x] 1.1 `DeltaState` 记录第一个非空 delta 的 monotonic 时间（正文或思考）
- [x] 1.2 `_run_steps` 在 `provider.generate` 前记请求起点，在 `model/response.payload` 写 `first_token_ms` / `streamed`
- [x] 1.3 `minihns run` 增加 `--stream`；传 `on_delta` / `on_reasoning`，正文增量写 stdout；默认路径不变
- [x] 1.4 E1 runner 传 `--stream`，从 `model/response` 读 `first_token_ms` / `streamed` 并写入报告

## 2. 判据

- [x] 2.1 CLI 黑盒：`run --stream` 的 mock 日志有数值 `first_token_ms`，`model/response` 有 `streamed=true`；默认 run 为 null/false
- [x] 2.2 不变量：日志没有 `model/delta`；`replay` 逐点相等；`--events jsonl` 不含 delta
- [x] 2.3 E1：三任务 mock + 真实基线 `first_token_ms` 非 null，报告 30 字段
- [x] 2.4 真实端点：qwen3.8 一次，`first_token_ms` 小于 `model_latency_ms`

## 3. 收尾

- [x] 3.1 真实端点验收
- [x] 3.2 UAT（人跑或授权独立子代理）：E1 场 5 重判
- [x] 3.3 变异测试一轮
- [x] 3.4 Learning Gate
