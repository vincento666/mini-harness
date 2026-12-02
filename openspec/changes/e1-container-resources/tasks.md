# Tasks: E1 容器与资源

## 1. 后端与字段

- [x] 1.1 `tb2_docker.py` 转正入口，记录镜像 digest
- [x] 1.2 报告加 `env{backend,cpu,mem_limit,timeout_s,image_digest}`
- [x] 1.3 资源参数 1x / 3x 透传

## 2. 噪声隔离

- [x] 2.1 `infra_error` 计数与报告标红阈值
- [x] 2.2 docker 不可用与任务失败可区分
- [x] 2.3 Harbor smoke 的可复现入口

## 3. 判据

- [x] 3.1 1x/3x 各 3 次差异被记录
- [x] 3.2 删除镜像/停 daemon 时报告不误判为模型失败

## 4. 收尾四项

- [x] 4.1 真实端点验收（一个 TB2 任务在两种资源下各跑一次）
- [ ] 4.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-container-resources-uat.md`）
- [ ] 4.3 变异测试一轮（infra_error 混淆、digest 漏采）
- [ ] 4.4 Learning Gate
