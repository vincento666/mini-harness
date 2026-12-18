# design

## 边界

- **壳（seam：核心纯函数 + 组件测试）**：`shell/src/core/workspaces.ts` 新增 `fullAccessUnavailableReason(capabilities)`，返回 `null`（可选）或点名缺哪个 flag 的原因；`planSessionBody` 与 `Composer.tsx` 共用它。`capabilities` 为 `null` 时返回「尚未读到宿主的 capabilities」，不把「没读到」伪装成「服务端没开」。
- **启动器（seam：desktop Node 单测 + 真机拓扑）**：`scripts/portable/start.sh` / `start.cmd` 只改 host 参数表，仍固定 `BIND_HOST=127.0.0.1`；host 自己的远程门槛继续生效（远程可达时给该 flag 会退出 2）。
- **宿主（不变）**：`cli/host.py` 的 `_capabilities` 与 `HostState` 不动；它本来就是「启动 flag 的启动期快照」。`loop/settings.py` 与 `session/assembly.py` 的审批装配不动。

## 为什么不是改默认值

把 `allow_*` 默认改成 `true` 会让「服务器级许可」失去意义，并让远程可达场景绕过 `--os-write-deny` 的既有禁令。打包启动器是「谁启动 host、谁给许可」的正确落点。

## 测试策略

1. 先红：`shell/tests/core/workspaces.test.ts` 断言单缺 auto 时原因只含 `--allow-auto-approval`、不含 `--allow-danger-full-access`；`capabilities=null` 时原因含「尚未读到」。`shell/tests/components/ComposerPermission.test.tsx` 断言单缺时菜单项 `disabled` 且 `title` / 行内原因点名缺的 flag，双开时可选且无原因行。
2. 先红：`desktop/test/portable-permissions.test.mjs` 从两个启动脚本里截出 host 命令段，断言两个 flag 都在。
3. 真机：用与 `start.sh` 相同的 host 参数起真实 host，`GET /health` 两键为 `true`；`POST /sessions` 建 `danger-full-access` + `auto` 会话，`session/start` / `turn/start` 回显两轴、写工具 `OK` 且无 `approval/request`；壳截图 1440×720 证明菜单可选。
