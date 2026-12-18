# UAT：release-signing

**执行者与判决者都不是实现者**；只有需要真实 SignPath 账号/真实 GPG 私钥的场次才升级给人（先问「继续代跑还是人来跑」）。
证据一律贴命令/CI 运行链接/日志原文，不接受自述。

| 场次 | 前提 | 观察点 | 判据 | 结论 |
| --- | --- | --- | --- | --- |
| U1 无凭据显式跳过 | 仓库未配 `SIGNPATH_*`、`LINUX_GPG_PRIVATE_KEY` | Windows 腿日志与注解；Linux `assets/`；release 资产列表 | 出现 `WINDOWS_SIGNING 未签名` 与 `LINUX_SIGNING 未签名`；产物名含 `-unsigned`；`checksums.txt` 存在且能 `sha256sum -c`；`checksums.txt.asc` 不存在；release 仍成功 | |
| U2 SignPath 打包期签名 | 配好四件 `SIGNPATH_*`（需组织侧开通） | `WINDOWS_SIGNING 已签名`、`WINDOWS_SIGNATURE … status=Valid`；`signtool verify /pa /v` | setup、portable 与 `win-unpacked/mini-harness.exe` 均 `Valid`；签名在打包阶段完成 | |
| U3 feed 与签名后字节一致 | 同 U2 | 同 release 的 `latest.yml`、`.blockmap`、setup.exe | `openssl dgst -sha512 -binary setup.exe \| openssl base64 -A` 等于 `latest.yml` 的 `sha512`；`files[].size` 等于 exe 字节数；blockmap 与 exe 同一批上传 | |
| U4 GPG 分离签名 | 配好 `LINUX_GPG_PRIVATE_KEY`（可带口令/KEY_ID） | `checksums.txt`、`checksums.txt.asc` | `gpg --verify checksums.txt.asc checksums.txt` 通过；`sha256sum -c checksums.txt` 全 OK；日志只有 `LINUX_SIGNING 已签名`，无密钥内容 | |
| U5 文档可照做 | 只用 `docs/release/signing.md` | secret 清单、Artifact configuration、用户校验命令 | 清单与 workflow 里的变量名逐字一致；验证命令可复制执行；macOS 现状与下一轮写清 | |

坏法清单（变异种子）：缺凭据仍生产无 `-unsigned` 的产物名；缺凭据静默通过且无「未签名」行；签名失败时降级继续发 release；
先签安装器再改 feed/blockmap；把 token/私钥打印进日志；`checksums.txt` 漏掉某一端安装包；GPG 签名对象不是 `checksums.txt`。
