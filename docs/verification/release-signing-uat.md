# UAT：release-signing

执行者与判决者都不是实现者；需要真实 SignPath 账号/GPG 私钥的场次先问人「继续代跑还是人来跑」。
证据贴命令、CI 运行链接或日志原文，不接受自述。

| 场次 | 前提 | 判据 |
| --- | --- | --- |
| U1 nightly 不签 | 推 `integration/nightly-*` | 出现 `WINDOWS_SIGNING nightly 未签名：…`；无模块安装、无签名请求；产物名含 `-unsigned` |
| U2 无凭据的 RC | `release/*`，未配 `SIGNPATH_*` | 出现 `WINDOWS_SIGNING RC 未签名：…`；产物名含 `-unsigned`；release 正常 |
| U3 SignPath 签名 | `release/*` + 四件 `SIGNPATH_*` | 每次请求停在「等待审批」，Approvers 批准后才继续；`WINDOWS_SIGNATURE … status=Valid`；subject 是 `SignPath Foundation` |
| U4 feed 一致 | 同 U3 | `openssl dgst -sha512 -binary setup.exe \| openssl base64 -A` 等于 `latest.yml` 的 `sha512`；`size` 等于字节数；blockmap 同批上传 |
| U5 Linux GPG | 配 `LINUX_GPG_PRIVATE_KEY` | `gpg --verify checksums.txt.asc checksums.txt` 与 `sha256sum -c checksums.txt` 全过；日志无密钥内容 |
| U6 文档可照做 | 只用 `docs/release/signing.md` | 变量名与 workflow 逐字一致；写明 nightly 不签、Approvers 点批准、发布者是 Foundation、GPG 不保护更新链路 |

坏法清单：nightly 也签；缺凭据静默且无「未签名」行；签名失败/审批超时仍发 release；先签安装器再改 feed/blockmap；
token/私钥进日志；`checksums.txt` 漏包；GPG 签错对象；把 GPG 写成更新保护。
