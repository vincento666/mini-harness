# Tasks: E1 真实子集适配

## 1. GAIA

- [x] 1.1 `fetch_gaia.py`：按 manifest 下载 validation 子集与附件到缓存，校验哈希
- [x] 1.2 6 题（L1/L2/L3 各 2），只选本地附件可解题；生成 `prompt.md` / `workspace` / `check.py` / `meta.json`
- [x] 1.3 答案 normalization 与精确匹配；`oracle: absent` 标注与 null 基线

## 2. τ-bench

- [x] 2.1 `fetch_tau.py`：retail 6 场景 + 初始 DB + policy
- [x] 2.2 工作区 `db.py` 工具与 `request.md`；单轮输入
- [x] 2.3 check 比对最终 DB 状态与政策约束

## 3. 共享

- [x] 3.1 manifest 哈希校验与缓存目录；`.gitignore`
- [x] 3.2 n≥3 跑法与 success_rate / pass^k / 步数 / 成本汇总
- [x] 3.3 来源文档记录版本、split、许可证、适配差异

## 4. 收尾四项

- [ ] 4.1 真实端点验收（GAIA / τ-bench 各 ≥3 trial）
- [ ] 4.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-real-benchmark-subsets-uat.md`）
- [ ] 4.3 变异测试一轮（哈希、答案 normalization、DB 终态）
- [ ] 4.4 Learning Gate
