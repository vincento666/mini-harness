# Tasks

## 1. 红 → 绿

- [x] 1.1 在 `tests/test_context_fold.py` 加「系统提示声明代码围栏格式」用例（先红：断言「三反引号围栏」「标注语言」）
- [x] 1.2 在 `src/mini_harness/events/fold.py` 的 `SYSTEM_PROMPT` 加格式约定 → 用例转绿

## 2. 门禁与验收

- [ ] 2.1 `uv run ruff format --diff src tests`、`ruff check`、`mypy --strict src` 全绿
- [ ] 2.2 `coverage erase/run/combine/report --fail-under=94` 全绿
- [ ] 2.3 真实端点：不带围栏提示词的 `run` 会话里检查 `model/response.content` 是否出现围栏；如实记录「提高到 N/M，剩余由上游模型决定」
- [ ] 2.4 变异：删掉格式约定那一句 → 1.1 必须变红；还原
- [ ] 2.5 Learning Gate：写进 `docs/lessons.md`（可执行项落 `tests/test_context_fold.py`）
