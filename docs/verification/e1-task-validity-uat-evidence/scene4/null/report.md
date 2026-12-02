# Eval report: fix-tests (null)

- commit: `31d71c8-dirty`
- digest: `012cab4e411ce739c1f7cde93c7ab83d05836e940cf0b9210b356f06f504ac3b`
- provider: `null`
- config: `{'label': 'default', 'run_args': []}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `False`
- steps: `0`
- tool_calls: `0`
- tokens: `0` in / `0` out
- cache: `0` read / `0` write
- first_token_ms: `None` (streamed `False`)
- model_latency_ms: `None`
- peak_context: `0`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.225s` (agent 0.0 ms / check 224.4 ms / replay 0.0 ms)
- max_concurrency: `0`
- approvals / denials: `0` / `0` (unavailable `0`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-qqzl0yus/workspace`
- session log: `None`
- agent exit: `0`
- check exit: `1`
- replay exit: `-1`

## Final answer

```text
(no final answer)
```

## Reasoning

```text
(none)
```

## Agent output

```text
(no output)
```

## Check output

```text
FF                                                                       [100%]
=================================== FAILURES ===================================
___________________________________ test_add ___________________________________

    def test_add() -> None:
>       assert add(2, 3) == 5
E       assert -1 == 5
E        +  where -1 = add(2, 3)

test_calc.py:5: AssertionError
___________________________________ test_mul ___________________________________

    def test_mul() -> None:
>       assert mul(3, 4) == 12
E       assert 7 == 12
E        +  where 7 = mul(3, 4)

test_calc.py:9: AssertionError
=========================== short test summary info ============================
FAILED test_calc.py::test_add - assert -1 == 5
 +  where -1 = add(2, 3)
FAILED test_calc.py::test_mul - assert 7 == 12
 +  where 7 = mul(3, 4)
2 failed in 0.03s
```
