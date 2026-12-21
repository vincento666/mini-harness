"""S5：Linux secret-tool 真实读写、钥匙串优先于受管文件、rc=127 回落。"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from mini_harness.credentials import (
    CredentialFailure,
    Credentials,
    SecretToolKeychain,
    _run_command,
    detect_keychain,
)

print("[S5] DBUS_SESSION_BUS_ADDRESS →", os.environ.get("DBUS_SESSION_BUS_ADDRESS", "<未设置>"))
backend = detect_keychain()
print("[S5] detect_keychain() →", backend)

home = Path(tempfile.mkdtemp(prefix="uat-s5-"))
home.chmod(0o700)
calls: list[tuple[str, ...]] = []


def logging_runner(argv: tuple[str, ...], stdin: str | None) -> tuple[int, str, str]:
    """真跑命令，只额外记 argv：用来验证值不进 argv。"""
    calls.append(argv)
    return _run_command(argv, stdin)


keychain = SecretToolKeychain(runner=logging_runner)
creds = Credentials(environ={}, home=home, keychain=keychain)
print("[S5] put →", creds.put("UAT_REAL_KEY", "sk-real-via-put"))
print("[S5] 写入后 .credentials.yaml →", (home / ".credentials.yaml").read_text(encoding="utf-8").strip())
print("[S5] secret-tool 里真实读回 →",
      subprocess.run(["secret-tool", "lookup", "service", "minihns", "name", "UAT_REAL_KEY"],
                     capture_output=True, text=True).stdout.strip())

# 钥匙串优先于受管文件：把文件里的值改成另一个
(home / ".credentials.yaml").write_text(
    'version: 1\nrefs:\n  UAT_REAL_KEY: "sk-from-file-not-keychain"\n', encoding="utf-8"
)
(home / ".credentials.yaml").chmod(0o600)
print("[S5] 文件与钥匙串值不同时 resolve →", creds.resolve("UAT_REAL_KEY"))

print("[S5] 删除 →", creds.delete("UAT_REAL_KEY"))
deleted = subprocess.run(["secret-tool", "lookup", "service", "minihns", "name", "UAT_REAL_KEY"],
                         capture_output=True, text=True)
print("[S5] 删除后 secret-tool lookup rc →", deleted.returncode, "| stdout →", repr(deleted.stdout))
print("[S5] 删除后 resolve（文件里也没有）→", creds.resolve("UAT_REAL_KEY"))

print("[S5] 实际调用过的 argv（值不应出现）→")
for argv in calls:
    print("   ", argv)
print("[S5] 任一 argv 含密钥值 →",
      any("sk-real-via-put" in part for argv in calls for part in argv))

# rc=127：命令不可用 → 关掉后端、回落受管文件
def missing_runner(argv: tuple[str, ...], stdin: str | None) -> tuple[int, str, str]:
    return 127, "", ""

home2 = Path(tempfile.mkdtemp(prefix="uat-s5b-"))
home2.chmod(0o700)
(home2 / ".credentials.yaml").write_text(
    'version: 1\nrefs:\n  FALLBACK_KEY: "sk-from-managed-file"\n', encoding="utf-8"
)
(home2 / ".credentials.yaml").chmod(0o600)
creds2 = Credentials(environ={}, home=home2, keychain=SecretToolKeychain(runner=missing_runner))
print("[S5] rc=127 时 resolve →", creds2.resolve("FALLBACK_KEY"))
print("[S5] rc=127 后后端被关掉（实例内）→", creds2._keychain is None)
print("[S5] rc=127 时 put →", creds2.put("FALLBACK_KEY2", "sk-written-to-file"))
print("[S5] rc=127 put 后文件 →", (home2 / ".credentials.yaml").read_text(encoding="utf-8").strip())


# 非 127 的非零（未找到）→ 回落文件，不关后端
def notfound_runner(argv: tuple[str, ...], stdin: str | None) -> tuple[int, str, str]:
    return 1, "", "not found"

creds3 = Credentials(environ={}, home=home2, keychain=SecretToolKeychain(runner=notfound_runner))
print("[S5] 未找到（rc=1）时 resolve →", creds3.resolve("FALLBACK_KEY"))
print("[S5] 未找到后后端仍可用 →", creds3._keychain is not None)
print("[S5] sys.platform →", sys.platform, "（darwin 分支本机无法验证）")
