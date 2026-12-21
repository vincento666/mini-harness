"""S3：v1 → v2 迁移与 .bak（先读回确认、0600、同键不同 token 不迁移、失败不碰 v1）。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/workspace/uat-scratch")
from harness import (  # noqa: E402
    BIN, ROOT, Host, env_for, make_home, send_message, start_endpoint, write_v1,
)

server, base_url = start_endpoint()
print("[S3] 假端点:", base_url)


def show(tag: str, conf: Path, home: Path) -> None:
    providers = conf / "providers.json"
    print(f"{tag} providers.json →", providers.read_text(encoding="utf-8"))
    print(f"{tag} providers.json.bak 存在 →", (conf / "providers.json.bak").exists(),
          "| 权限 →", oct((conf / "providers.json.bak").stat().st_mode & 0o777)
          if (conf / "providers.json.bak").exists() else "-")
    cred = home / ".credentials.yaml"
    print(f"{tag} .credentials.yaml 存在 →", cred.exists(),
          "| 权限 →", oct(cred.stat().st_mode & 0o777) if cred.exists() else "-")
    if cred.exists():
        print(f"{tag} .credentials.yaml ↓\n{cred.read_text(encoding='utf-8')}")


# ---------- M1：正常迁移 ----------
tmp = Path(tempfile.mkdtemp(prefix="uat-m1-"))
home, conf = make_home(tmp)
write_v1(conf, [{
    "id": "legacy001", "mode": "custom", "preset": "", "provider": "openai",
    "base_url": base_url, "model": "uat-model", "proxy": "",
    "api_key_env": "MINIHNS_PROVIDER_LEGACY001_API_KEY", "token": "sk-v1-legacy-token",
}], "legacy001")
print("[M1] 迁移前 ↓"); show("[M1][前]", conf, home)
host = Host(env_for(home, conf))
ready = host.wait_ready()
print("[M1] ready:", ready)
listed = host.call("GET", "/providers")
print("[M1] GET /providers →", listed.status_code, listed.text)
sess = host.call("POST", "/sessions", {"provider_id": "legacy001"})
print("[M1] 建会话 →", sess.status_code, sess.text)
if sess.status_code == 201:
    status, seen = send_message(host, sess.json()["session_id"], "ping")
    print("[M1] 消息（迁移后是否仍用旧 token）→", status, seen)
show("[M1][后]", conf, home)
out, err = host.stop()

# ---------- M2：同键不同 token → 不迁移 ----------
tmp = Path(tempfile.mkdtemp(prefix="uat-m2-"))
home, conf = make_home(tmp)
write_v1(conf, [
    {"id": "p001", "mode": "preset", "preset": "deepseek", "provider": "deepseek",
     "base_url": base_url, "model": "uat-model", "proxy": "",
     "api_key_env": "DEEPSEEK_API_KEY", "token": "sk-token-A"},
    {"id": "p002", "mode": "preset", "preset": "deepseek", "provider": "deepseek",
     "base_url": base_url, "model": "uat-model", "proxy": "",
     "api_key_env": "DEEPSEEK_API_KEY", "token": "sk-token-B"},
], "p001")
before = (conf / "providers.json").read_text(encoding="utf-8")
host = Host(env_for(home, conf))
print("[M2] ready:", host.wait_ready())
sess = host.call("POST", "/sessions", {"provider_id": "p001"})
print("[M2] 建会话 →", sess.status_code, sess.text)
if sess.status_code == 201:
    status, seen = send_message(host, sess.json()["session_id"], "ping")
    print("[M2] 消息 →", status, seen)
out, err = host.stop()
print("[M2] host stderr 里与迁移相关的行 →",
      [line for line in err.splitlines() if "CREDENTIALS" in line or "迁移" in line])
after = (conf / "providers.json").read_text(encoding="utf-8")
print("[M2] providers.json 未被改写 →", before == after)
show("[M2]", conf, home)

# ---------- M3：凭据写不进去 → 不碰 v1 ----------
tmp = Path(tempfile.mkdtemp(prefix="uat-m3-"))
home, conf = make_home(tmp)
write_v1(conf, [{
    "id": "legacy002", "mode": "custom", "preset": "", "provider": "openai",
    "base_url": base_url, "model": "uat-model", "proxy": "",
    "api_key_env": "MINIHNS_PROVIDER_LEGACY002_API_KEY", "token": "sk-v1-untouched-token",
}], "legacy002")
cred = home / ".credentials.yaml"
cred.write_text("version: 1\nrefs: {}\n", encoding="utf-8")
cred.chmod(0o644)  # 权限过宽：put 会以 CREDENTIALS_UNAVAILABLE 失败
before = (conf / "providers.json").read_text(encoding="utf-8")
host = Host(env_for(home, conf))
print("[M3] ready:", host.wait_ready())
sess = host.call("POST", "/sessions", {"provider_id": "legacy002"})
print("[M3] 建会话（v1 内联 token 仍可用）→", sess.status_code, sess.text)
if sess.status_code == 201:
    status, seen = send_message(host, sess.json()["session_id"], "ping")
    print("[M3] 消息 →", status, seen)
out, err = host.stop()
print("[M3] host stderr 里与迁移相关的行 →",
      [line for line in err.splitlines() if "CREDENTIALS" in line or "迁移" in line])
print("[M3] providers.json 未被改写 →", before == (conf / "providers.json").read_text(encoding="utf-8"))
print("[M3] .bak 存在 →", (conf / "providers.json.bak").exists())
print("[M3] .credentials.yaml 权限仍 →", oct(cred.stat().st_mode & 0o777),
      "| 内容 →", cred.read_text(encoding="utf-8").strip())

server.shutdown()
