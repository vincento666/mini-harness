# 夜间集成：三端可安装包（2026-12-17）

集成分支 `integration/nightly-2026-12-17`（基于 `main` @ `dd45448`）把六条功能分支与两条文档分支合并后，
用 `desktop-package.yml` 出三端未签名产物并跑安装/卸载冒烟。

- 打包与冒烟 run：<https://github.com/vincento666/mini-harness/actions/runs/49846723993>（14m54s，4 个 job 全成功）
- 免登录下载（prerelease 资产）：<https://github.com/vincento666/mini-harness/releases/tag/nightly-20261216>
- Actions artifact（需登录）：上面那条 run 页面的 Artifacts 区（`mini-harness-linux-x64-appimage-unsigned` /
  `-macos-arm64-dmg-unsigned` / `-windows-x64-nsis-unsigned`）

## 1. 合并了什么

| 分支 | 合并时 head | 内容 |
| --- | --- | --- |
| `change/ci-noise-and-red` | `3c29a36` | CI 修红、三端矩阵并入壳层 `tsc`/`vitest`、`real-endpoint.yml` |
| `change/shell-session-start` | `637922d` | 首启 provider 引导（预设/自定义互斥、宿主持有 token、毛玻璃遮罩） |
| `change/portable-bundle` | `564edac` | 便携包与 `start`/`stop` 脚本、`portable.yml` |
| `change/desktop-distribution` | `03400fa` | Electron 壳 + electron-builder、`desktop-package.yml`（已含上一条的祖先） |
| `change/harness-feedback-loop` | `4977cf0` | 反馈闭环骨架（文档 + `scripts/feedback/`） |
| `review/full-audit-2026-12-16` | `72dbda4` | 全量审查与双线路线（只文档） |
| `plan/visual-release-roadmap` | `9e1e0ca` | 发布轨路线（只文档） |

七条全部合入，无遗漏。冲突只有一处：`.gitignore`（两侧新增的忽略项都保留：`shell/.e2e-*` 与 `desktop/node_modules|build|release`）。
相对 `main` 终态：`167 files changed, 15840 insertions(+), 937 deletions(-)`。

合并之外的三个改动（都不改 `main`）：

1. `gates.yml` / `desktop-package.yml` 的 push 触发面加 `integration/**`——本环境只有 SSH 部署密钥、没有 API token，
   `workflow_dispatch` 起不了，只能靠推送触发。
2. `desktop-package.yml`：字节数与 sha256 从 `sha256sum` 的裸输出改成 `::notice::` 注解；新增 `publish` job 把三端产物
   挂到 prerelease（Actions artifact 的下载要登录，prerelease 资产不用）。
3. `tests/test_cli_host_providers.py`：`0600`/`0700` 断言只在 POSIX 生效（Windows 的 `stat` 只报只读位，`S_IMODE` 恒不为 `0600`；
   目录 ACL 属 S4 轨道）。

## 2. 本机门禁实测

| 命令 | 结果 |
| --- | --- |
| `uv run pytest -q` | `1527 passed, 29 skipped in 681.50s` |
| `npm ci`（`shell/`） | `added 246 packages in 3s` |
| `npx tsc --noEmit` | 退出码 0，无输出 |
| `UV_FROZEN=1 npx vitest run` | `Test Files 77 passed (77)` / `Tests 563 passed (563)`，39.94s |

## 3. CI：三端打包与冒烟（run 49846723993，`efdb198`）

判据（三端一致）：安装/解包 → `start` → 首页 200 → `/api/health` 200 → 停止/卸载 → 退出或可执行文件消失。

| job | 结论 |
| --- | --- |
| 打包与冒烟（linux-x64-appimage） | success |
| 打包与冒烟（macos-arm64-dmg） | success |
| 打包与冒烟（windows-x64-nsis） | success |
| 挂到 prerelease（匿名可下载） | success |

冒烟注解原文（公开运行页可直接读到）：

```text
SMOKE linux AppImage PASS
SMOKE linux deb PASS package=mini-harness-desktop
SMOKE macos dmg PASS
NSIS PASS index=200 health=200
NSIS uninstall PASS
portable PASS index=200 health=200
portable result: {"index":200,"health":200,"root":"C:\\Users\\runneradmin\\AppData\\Roaming\\mini-harness-desktop\\runtime\\0.1.0","url":"http://127.0.0.1:19420"}
```

## 4. 产物

字节数与 sha256 均来自 CI（`::notice::ARTIFACT`），远端 `content-length` 与本地下载三方一致；
本地 `sha256sum -c SHA256SUMS-*.txt` 六条全 `OK`。

| 文件 | 字节 | sha256 |
| --- | --- | --- |
| `mini-harness-0.1.0-win-x64-setup-unsigned.exe`（NSIS） | 120357551 | `10500662dc7a4f77d0f957c4961ba047fbdbc04fd7f757b9a58a85e9b7d69999` |
| `mini-harness-0.1.0-win-x64-portable-unsigned.exe` | 120127411 | `54fa36ce8c32d64fb06d0939a26ad6251105305da38c6bdb0afce561f86f05b9` |
| `mini-harness-0.1.0-mac-arm64-unsigned.dmg` | 144705406 | `eaffc632c523425d15c388c3f6d39a0b1e1298d158b4210ffd6e3306054213c4` |
| `mini-harness-0.1.0-mac-arm64-unsigned.zip` | 140951519 | `dbe299d7acf74ca59e6759feeec8f7757a72872d168ce0d899f3514539e64263` |
| `mini-harness-0.1.0-linux-x86_64-unsigned.AppImage` | 162057547 | `f2cce0de1926f20a341f059cc3a067eab4a807c75044d494bd9a46d3effbc2da` |
| `mini-harness-0.1.0-linux-amd64-unsigned.deb` | 129172396 | `d6542ce87712e5c11ef0f61b29a9092efcb03e68878d662e9c770af1c19d84af` |

## 5. 本机独立复核（Linux x86_64，非 CI）

```text
# AppImage：--appimage-extract → 包内 runtime
mini-harness 已就绪：http://127.0.0.1:19420
runtime: index=200 health=200 token_len=43
smoke: root=/home/trae/.config/mini-harness-desktop/runtime/0.1.0
smoke: url=http://127.0.0.1:19420
smoke: index=200 health=200
smoke: PASS
./stop.sh → mini-harness 已停止。
port 19420 after stop: 000（连接被拒）

# deb：dpkg-deb -x 解包（无 root 安装）
deb runtime: index=200 health=200
stop ok
smoke: index=200 health=200 / smoke: PASS（包内 Electron 可执行文件）
```

结构核对（本机无 `file` 命令，按 magic 判）：`mini-harness.app/Contents/MacOS/mini-harness` 与
`Resources/runtime/bin/python3.13` 都是 `Mach-O 64 arm64`，`Info.plist` 存在；两个 Windows exe 均为 `PE`。
macOS 的 dmg 挂载与 Windows 的安装/卸载只能在各自 runner 上跑，原文见第 3 节。

## 6. 门禁（gates）现状：windows 腿红，与出包无关

- `main` 基线的最近三轮就是红的：`gates` run 49698334244（windows 红 / ubuntu 红）、49453042542（两端红）、
  49496302012（ubuntu 红 / windows 取消）。`change/ci-noise-and-red` 想修的就是这条红，但它最后几轮 gates 是草稿 PR
  跳过（1s、`Skipped`），修完没在 CI 上验证过。
- 集成分支四轮：

  | run | 提交 | ubuntu | macos | windows |
  | --- | --- | --- | --- | --- |
  | 49846724049 | `efdb198` | 绿 | 绿 | 红 |
  | 49852046501 | `51b4254` | 红（`pytest` 退出 1，摘要里一行 `FAILED` 都没有，疑似 runner 侧 flake） | 取消 | 红 |
  | 49857000146 | `e5f8103`（空提交重跑） | 绿 | 绿 | 红 |

- windows 红的用例（annotation 原文，共 5 条起）：`test_cli_chat.py::test_ctrl_c_mid_turn_prints_the_aborted_note`、
  `test_cli_chat.py::test_the_first_delta_is_visible_before_the_turn_ends`、
  `test_cli_host_artifacts.py::test_live_and_ended_sessions_serve_their_own_workspaces`（`assert 'hello\r\n' == 'hello\n'`）、
  `test_cli_host_artifacts.py::test_media_types_and_headers`（`assert '6' == '5'`）、`test_cli_host_static.py::test_static_assets_*`。
  是 seam ⑥ 真子进程的换行（CRLF）与计时假设，属内核/测试轨道；为了出包去放宽它们等于放宽门禁，留给人裁。


## 7. 已知问题与代价

1. `SHA256SUMS-<artifact>.txt` 里混进了 `::notice::` 行（`::notice` 与校验和写进了同一条 `tee` 流），
   `sha256sum -c` 会给 `WARNING: 6 lines are improperly formatted`，六条校验本身全 `OK`。
   一行修复：把 notice 改到 `>&2`，下次出包会顺带修掉。
2. 产物全部未签名：Windows 会弹 SmartScreen、macOS 首次打开被 Gatekeeper 拦（ADR-0068 记的内测预期）。
3. 三个平台都只有 x64（Linux/Windows）与 arm64（macOS），没有交叉产物。
4. `gates` 的 windows 腿仍是红（原因见第 6 节），ubuntu 腿在 runner 空载时能绿、负载高时会红，属既有 flake。

## 8. 追加（2026-12-17 04:00）：合并 `change/shell-ui-dsh-alignment`

`6fb8d59`（`7eace21` 按静态原型移植视觉与布局 + `6fb8d59` 验收证据索引）合进集成分支，
合并提交 `d316be1c`，与前一批 `portable`/`desktop` 改动没有文件重叠，**无冲突**。

本机（合并后）：`npm ci` 246 包；`npx tsc --noEmit` 退出 0；`UV_FROZEN=1 npx vitest run` —
`Test Files 77 passed (77)` / `Tests 566 passed (566)`；`UV_FROZEN=1 npx playwright test
--config playwright.start.config.ts` — `14 passed (27.1s)`（start-onboarding 全绿）。

打包与冒烟：run <https://github.com/vincento666/mini-harness/actions/runs/49887377265>（提交 `8ff5fa62`），
四个 job 全成功；prerelease `nightly-20261216` 的资产被 `--clobber` 覆盖为新产物（tag 没换、旧资产没删）。

| 文件 | 字节 | sha256 |
| --- | --- | --- |
| `mini-harness-0.1.0-win-x64-setup-unsigned.exe` | 120365225 | `5bdb7ad00a0a051f445dc245672667bf632874a82caf47735527a92334e9366f` |
| `mini-harness-0.1.0-win-x64-portable-unsigned.exe` | 120135088 | `833ad20bf6f9d45d3c52b4ea125737816f7d824f54722928e205828fbe791b85` |
| `mini-harness-0.1.0-mac-arm64-unsigned.dmg` | 144713820 | `25e7132dbb6a07790d0e9a2c9508eea26a56dbaad57d4e84633633d31e31a60f` |
| `mini-harness-0.1.0-mac-arm64-unsigned.zip` | 140960959 | `db3acf67812d41176edcde11d07dac8b9135b4cbec5b4187a2b9958bd0c5ea84` |
| `mini-harness-0.1.0-linux-x86_64-unsigned.AppImage` | 162069779 | `62b56eefc2904ff26747f81fc331cf6fbee1f37a4123d6203937a15b5dcacf94` |
| `mini-harness-0.1.0-linux-amd64-unsigned.deb` | 129182400 | `9c24d5b0e2450b2478d5a136fc5653180ef9ec18a92b2d9bf5d0885113488525` |

冒烟注解原文：`SMOKE linux AppImage PASS`、`SMOKE linux deb PASS package=mini-harness-desktop`、
`SMOKE macos dmg PASS`、`NSIS PASS index=200 health=200`、`NSIS uninstall PASS`、
`portable PASS index=200 health=200`。本机在 Linux 上复跑新包：AppImage 与 deb 解包后
`index=200 health=200`、Electron `--smoke` 均 `smoke: index=200 health=200 / PASS`、`stop.sh` 后端口
`000`；macOS zip 主程序与 `runtime/bin/python3.13` 仍是 `Mach-O 64 arm64`，两个 Windows exe 仍是 `PE`。

macOS runner 容量是这个仓库的真实失败面：本轮共触发 5 次才拿到 `macos-15`，前 4 次都在排队
3–17 分钟后被取消，注解为 `The job was not acquired by Runner of type hosted even after multiple attempts`；
`macos-14` 排队约 3 分钟就被取消。重试只能整条 workflow 重触发（Actions 的 re-run 要登录），
所以 `desktop-package.yml` 里留了一行 `# 重试轮次: 1（macos-15）` 作为本轮触发点，属于过程痕迹。


## 9. 追加（2026-12-17 05:30）：合并 `shell-ui-polish-2` / `app-auto-update`，发 0.1.1 正式 release

两条分支都基于 `649dd2e`（本集成分支当时的 head），按序合入：

| 合并提交 | 来源 | 内容 |
| --- | --- | --- |
| `614af14` | `change/shell-ui-polish-2` @ `101130c`（代码 head `4474963`） | 标题条/tab 按 dsh 布局、产品名去流光、步骤回显与执行态 |
| `34c3e5f` | `change/app-auto-update` @ `2117b10` | electron-updater 更新通道、`electron-builder.config.cjs`、Windows zip 通道、`latest*.yml` 生成、publish 发正式 release、`update-e2e` job |
| `b24c189` | 本分支 | 版本 `0.1.0` → `0.1.1`（唯一的 release 提交） |

**冲突**：两分支唯一重叠的文件是 `shell/src/components/SessionSidebar.tsx`，git 自动合并成功且两处意图都在
（polish-2 给设置弹窗加的 `flush` / `cardClassName="settings-dialog"`，app-auto-update 在关于弹窗里追加的
`<UpdatePanel />`），无需人工取舍；合并后全仓无冲突标记。

**版本**：`pyproject.toml` / `src/mini_harness/__init__.py` / `desktop/package.json` / `shell/package.json`
四处 + 两个 `package-lock` 根版本 + `uv.lock` 的 editable 包版本一起到 `0.1.1`。`scripts/version.mjs` 的落点
从三个扩到四个（原来不含 `shell/package.json`），两个 lock 一并遍历。`uv lock` 在本沙箱因
`aiohttp 4.0.0a0` 被 yank 而无法解析（与本次改动无关），因此 `uv.lock` 里只有那一行手改。

**`update-e2e` 的目标版本改成现算**：该 job 原来写死「升到 0.1.1」，仓库一到 0.1.1 就退化成
「0.1.1 → 0.1.1」（更新永远不可用，绿红都不再说明线路可用）。现在取 `desktop/package.json` 的当前版本
+ 1 个补丁，断言也全部改成对 `NEW_VERSION` 比对。

### 9.1 本机门禁（measured）

| 命令 | 结果 |
| --- | --- |
| `npm ci`（`shell/`） | 安装成功 |
| `npx tsc --noEmit` | 退出码 0，无输出 |
| `UV_FROZEN=1 npx vitest run` | `Test Files 78 passed (78)` / `Tests 580 passed (580)`，33.63s |
| `UV_FROZEN=1 npx playwright test --config playwright.start.config.ts` | `14 passed (26.0s)` |
| `UV_FROZEN=1 npx playwright test`（主 E2E） | `50 passed (1.3m)` |
| `cd desktop && npm ci && npm test` | `# tests 48` / `pass 47` / `fail 0` / `skip 1` |
| `UV_FROZEN=1 uv run pytest -q` | `1532 passed, 29 skipped in 700.88s` |

### 9.2 三端打包、冒烟与发布（CI run 49977198991，提交 `b24c189`）

运行页：<https://github.com/vincento666/mini-harness/actions/runs/49977198991>（6 个 job 全 success）
正式 release：<https://github.com/vincento666/mini-harness/releases/tag/nightly-20261217-b24c189>
（`--latest`、非 prerelease；`releases/latest` 已指向它）

| job | 结论 |
| --- | --- |
| 打包与冒烟（linux-x64-appimage） | success |
| 打包与冒烟（macos-arm64-dmg） | success（本轮一次拿到 `macos-15`，无排队取消） |
| 打包与冒烟（windows-x64-nsis） | success |
| 发正式 release（GitHub 更新源，匿名可下载） | success |
| 真机更新一次（ubuntu-latest） | success（0.1.1 → 0.1.2） |
| 真机更新一次（windows-latest） | success（0.1.1 → 0.1.2） |

冒烟注解原文（运行页匿名可读）：

```text
SMOKE linux AppImage PASS
SMOKE linux deb PASS package=mini-harness-desktop
SMOKE macos dmg PASS
NSIS PASS index=200 health=200
NSIS uninstall PASS
portable PASS index=200 health=200
portable result: {"version":"0.1.1","index":200,"health":200,"root":"C:\\Users\\runneradmin\\AppData\\Roaming\\mini-harness-desktop\\runtime\\0.1.1","url":"http://127.0.0.1:19420"}
UPDATE E2E linux PASS old=mini-harness-0.1.1-linux-x86_64-unsigned.AppImage new=mini-harness-0.1.2-linux-x86_64-unsigned.AppImage
UPDATE E2E windows PASS old=0.1.1 new=0.1.2
```

### 9.3 七件产物 + 更新元数据（`::notice::ARTIFACT` 原文）

十三份文件全部下载到本地复核：本地 `sha256`、远端 `content-length`、CI 注解三者一致。

| 文件 | 字节 | sha256 |
| --- | --- | --- |
| `mini-harness-0.1.1-win-x64-setup-unsigned.exe` | 133643913 | `f30b785da37e05eb4a99671f6be7c7615bb2c7301e8460d07d9422a2fee72ef7` |
| `mini-harness-0.1.1-win-x64-portable-unsigned.exe` | 120452708 | `5173ec9c1d04465d87a61fbc899b51e19e31de1411063e677b677d990c3455fc` |
| `mini-harness-0.1.1-win-x64-unsigned.zip` | 169569715 | `040d9bd8bbdc0cc3c61248346852ca9d0e4474ffd36386bb2887cfc4153d3344` |
| `mini-harness-0.1.1-mac-arm64-unsigned.dmg` | 145235672 | `3661347ea3e9da1d1bea62f1b9f52f2711984d04125b2dfa6b4c8f967056a70e` |
| `mini-harness-0.1.1-mac-arm64-unsigned.zip` | 141446885 | `80bb0169904a06513bbcb737c954c96e85689318c5949512517cfbfbf4a04997` |
| `mini-harness-0.1.1-linux-x86_64-unsigned.AppImage` | 162590306 | `8f4615d09f3d3d89e675a87c17781e68791b4cf03eb3f2bf0222965971f5f80c` |
| `mini-harness-0.1.1-linux-amd64-unsigned.deb` | 129535660 | `a6e381c104908790d35a4f0f3a568f7814b3e341ea2e526911ef9f006012f9a4` |
| `latest.yml` | 412 | `68c09b5bfa50c174bbddeb86ac20d564c8c40f43b5dcf0df064e43ba7507c120` |
| `latest-mac.yml` | 601 | `0ecbb5e94f67a94b12106dde73ba22b154d2b5c4a0203d23b76fab5ef2e0587b` |
| `latest-linux.yml` | 420 | `1ac3e725157ef18998629457dfa9b072536e3f8eeb3a28929f345159a0a54493` |
| `mini-harness-0.1.1-win-x64-setup-unsigned.exe.blockmap` | 140868 | `981b3d660f4238b39c5d8c79a950d44761cae2def0c0dc64870bfc8d6990b0e0` |
| `mini-harness-0.1.1-mac-arm64-unsigned.dmg.blockmap` | 152260 | `4c831f2bcb2b89f59e6adcc20c849a82b0959e372bb8f90f0a37c6c2c5a9eddb` |
| `mini-harness-0.1.1-mac-arm64-unsigned.zip.blockmap` | 150642 | `d79cdcb4316d4cfd67d9687bd8da4caea3e2a57a76437451140f525afc6e3302` |

AppImage 的 blockmap 追加在文件尾部（feed 里是 `blockMapSize: 167542`），不存在独立 `.blockmap` 文件。

### 9.4 0.1.0 → 0.1.1 真实更新（Linux 本机，measured）

取**上一份 latest release**（`nightly-20261217-ad97877`，0.1.0）的 AppImage 当旧版本，不设置任何
`MINIHNS_UPDATE_URL`，让它走产物里烧进去的 GitHub provider（`releases/latest/download`）：

```text
updater: checking
updater: available 0.1.1
update-e2e: check phase=available version=0.1.1 message=发现新版本 0.1.1
updater: downloading 0.1.1
updater: downloaded 0.1.1
update-e2e: download phase=downloaded message=新版本 0.1.1 已下载，重启后安装
updater: installing 0.1.1
Executing: /tmp/update-e2e/mini-harness-0.1.1-linux-x86_64-unsigned.AppImage with args:
```

新版本自写结果：

```json
{"version":"0.1.1","index":200,"health":200,"root":"/home/trae/.config/mini-harness-desktop/runtime/0.1.1","url":"http://127.0.0.1:19420"}
```

- 旧 AppImage 文件被替换为 `mini-harness-0.1.1-linux-x86_64-unsigned.AppImage`，`sha256` 与 release 上的
  0.1.1 一致：`8f4615d09f3d3d89e675a87c17781e68791b4cf03eb3f2bf0222965971f5f80c`。
- 更新后的 AppImage 再跑 `--smoke`：`smoke: version=0.1.1` / `smoke: index=200 health=200` / `smoke: PASS`，
  退出码 0；停掉后 19420 端口回到 `000`。
- 三份 `latest*.yml` 的 `version` 都是 `0.1.1`，且 `releases/latest/download/latest-linux.yml` 匿名可读。

### 9.5 边界与未验证项

- `main`、`trial/agent-rd` 未动；未 force push；未删除任何远端分支。
- Windows 的「0.1.0 → 0.1.1」没有在真机跑：CI 的 `update-e2e` 用的是「package 产物 → 本地静态 feed →
  下一补丁版本」，本轮因此验的是 0.1.1 → 0.1.2（同一代码路径、同一机制）。0.1.0 → 0.1.1 在 Linux 上已实测。
- macOS 仍是降级通道：`check` 只到 `available`，确认后下载 dmg 由用户拖进「应用程序」，`quitAndInstall` 零调用；
  产物未签名未公证，首次打开会被 Gatekeeper 拦。
- `gates`（run 49977198874）与出包无关：发版时它还没跑完（windows 腿一贯最慢），而这条腿历史上红在既有
  seam ⑥ 用例上（见第 6 节），不为发版放宽门禁。

## 10. 追加（2026-12-17 05:40）：修 macOS 0.1.1 dmg 的「已损坏」

用户把 0.1.1 的 dmg 拖进「应用程序」后双击，系统弹「“mini-harness”已损坏，无法打开。你应该将它移到废纸篓」
（窗口标题 `mini-harness 0.1.1-arm64`，下载者是 Edge）。

### 10.1 定位（在 macos-15 上对已发布的坏 dmg 逐项测）

| 检查 | 原文 | 结论 |
| --- | --- | --- |
| `xattr -l` | 空 | 不是 quarantine 单方面造成的（从 dmg 里拷出来的 app 本身不带隔离属性） |
| `codesign -dv` | `flags=0x20002(adhoc,linker-signed)`、`Identifier=Electron` | bundle 只有链接器留下的桩签名，标识还停在 `Electron`：等于没签 |
| 结论 | —— | 成因是「bundle 没有有效签名」。arm64 的 macOS 把它和「签名被破坏」判成同一件事，于是给「已损坏」，连「无法验证开发者」的放行入口都没有 |

### 10.2 修法

`desktop/electron-builder.config.cjs` 的 `afterPack`：darwin 且没有证书时先 `xattr -cr`，再
`codesign --force --deep --sign -`，最后 `codesign --verify --deep --strict` 自检（不自洽就让构建红）。
有证书时不插手，避免把 Developer ID 覆盖成 ad-hoc。代价仍是未公证：用户首次打开会看到「无法验证开发者」，
需要到系统设置放行——这是未签名内测的既定预期，不是回归。

`desktop-package.yml` 新增门禁「校验 macOS dmg 的签名链（未签名构建走 ad-hoc）」：挂载 dmg → 打上
quarantine → `codesign --verify --deep --strict` 必须 exit 0 → `spctl` 预期 reject 但拒绝理由不能是
damaged / not signed at all / invalid signature → 用 `open` 走一次 LaunchServices → 报「已损坏」即红。

### 10.3 同版本替换（只动 mac）

正式 release `nightly-20261217-b24c189` 里只替换了 6 个 mac 文件（`--clobber`），Windows/Linux 一字节未动：
win setup 仍是 133643913、linux AppImage 仍是 162590306、deb 仍是 129535660；`releases/latest` 仍指向本 tag。

| 文件 | 字节 | sha256 |
| --- | --- | --- |
| `mini-harness-0.1.1-mac-arm64-unsigned.dmg` | 145343922 | `353e7a216b5c963cd514ded5ee511fdc1c74b01a1a79f947bea790f001b21601` |
| `mini-harness-0.1.1-mac-arm64-unsigned.zip` | 141561856 | `85fa03759c978e8bb87876fe2090c7cdd6bdbfcad65a4ceb35dccd3bbb5bbee0` |
| `mini-harness-0.1.1-mac-arm64-unsigned.dmg.blockmap` | 152603 | `f57c7a8a5d713ca9bfadc7f5380142cb962c7418aba0ca658a8a4fccd1c7c818` |
| `mini-harness-0.1.1-mac-arm64-unsigned.zip.blockmap` | 150146 | `6a69d96dfd359580cad0d28c5dfe0894774cd5bafd1d049953dd1dc356e4f30f` |
| `latest-mac.yml` | 601 | `1e21a7b614abc2079e25598624d5b732c4b590b53624d0d5ce11322cb633c2c0` |

本机下载复核：`145343922` 字节、sha256 与上表一致；`latest-mac.yml` 里 dmg/zip 的 `size` 与 `sha512` 同批。

### 10.4 替换后的实测（macos-15，对已发布的 dmg，原文见 `docs/verification/macos-dmg-sign/published-dmg.txt`）

```text
com.apple.quarantine: 0083;1797485307;Safari;
Identifier=com.minihns.desktop
CodeDirectory v=20400 size=492 flags=0x2(adhoc) hashes=9+3 location=embedded
Signature=adhoc
Sealed Resources version=2 rules=13 files=1431
codesign --verify --deep --strict (exit=0) → valid on disk / satisfies its Designated Requirement
spctl -a -vv --type execute (exit=3) → rejected（没有 damaged / not signed at all）
open -n app (exit=124) launched=yes
smoke: version=0.1.1 / smoke: index=200 health=200 / smoke: PASS
```

同一次 CI 的常规分支构建也跑过新门禁（run 49983892949，
`MACOS_VERIFY exit=0` / `MACOS_SPCTL exit=3 … rejected` / `MACOS_OPEN exit=124 launched=yes` / `SMOKE macos dmg PASS`），
说明这条门禁在流水线里也会一直生效，不是一次性手工验证。

## 11. 追加（2026-12-17 06:30）：发布纪律改成「先 prerelease，UAT 通过再 promote」

用户定的规则，后续所有构建都按这条走：**构建一律先发 prerelease，不直接正式发布**；把 prerelease 的字节交给
用户/独立代理做 UAT，UAT 通过之后才允许把它变成 `latest`。

落地：

- `desktop-package.yml` 的 `publish`：分支构建恒发 `--prerelease`；`--latest` 只有三个来源——`main`、
  `refs/tags/*`、人手动勾 `promote`（原 `latest` 输入改名，默认 `false`）。
- 新增 `promote-release.yml`（`workflow_dispatch`，必填 `tag` 与 `confirm=true`）：对已存在的 tag 执行
  `gh release edit --prerelease=false --latest`，**不重打字节**——UAT 验的必须就是发出去的那份，
  重新构建会换 sha256。
- 0.1.2（`change/patch-0.1.2`）按新规则只发 prerelease，`releases/latest` 仍是 0.1.1 的
  `nightly-20261217-b24c189`；等 0.1.2 的 UAT 通过再 promote。

同批改动：U2 的 `canCheck` 复位（`desktop/src/updater.mjs`，自动通道的 `available` 与 `up-to-date` 都复位，
含新增单测）、版本 `0.1.1` → `0.1.2`、独立 UAT 判决页与 25 份场次证据合入 `docs/verification/`。
