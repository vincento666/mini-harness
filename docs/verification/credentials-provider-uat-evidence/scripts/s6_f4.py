"""S6：F4 换 key 后下一条请求即生效（同一会话、不重启、不切模型）。"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/workspace/uat-scratch")
from harness import Host, make_home, env_for, start_endpoint, send_message, write_v2  # noqa: E402

server, base_url = start_endpoint()
tmp = Path(tempfile.mkdtemp(prefix="uat-s6-"))
home, conf = make_home(tmp)
host = Host(env_for(home, conf))
print("[S6] host ready:", host.wait_ready(), host.url)
print("[S6] 假端点 base_url:", base_url)

created = host.call(
    "POST", "/providers",
    {"mode": "custom", "base_url": base_url, "model": "uat-model", "token": "sk-uat-KEY1-aaaaaaaa"},
)
print("[S6] 建 provider →", created.status_code, created.text)
provider_id = created.json()["provider"]["id"]
print("[S6] has_token →", created.json()["provider"]["has_token"])

cred = home / ".credentials.yaml"
print("[S6] .credentials.yaml ↓")
print(cred.read_text(encoding="utf-8"))
print("[S6] 权限 →", oct(cred.stat().st_mode & 0o777), "目录", oct(home.stat().st_mode & 0o777))

session = host.call("POST", "/sessions", {"provider_id": provider_id})
print("[S6] 建会话 →", session.status_code, session.text)
session_id = session.json()["session_id"]

status, seen = send_message(host, session_id, "ping 一")
print("[S6] 第 1 条消息 →", status, seen)

# 同一键、同长度、原地改写（不重启 host、不切模型）
old = cred.read_text(encoding="utf-8")
new = old.replace("sk-uat-KEY1-aaaaaaaa", "sk-uat-KEY2-bbbbbbbb")
print("[S6] 改写前/后长度一致 →", len(old) == len(new), len(old), len(new))
cred.write_text(new, encoding="utf-8")

status, seen = send_message(host, session_id, "ping 二")
print("[S6] 第 2 条消息（同一会话，改 key 后）→", status, seen)

# 再删掉该键 → 下一条请求不带 Authorization（解析不到就不带，不拿旧值冒充）
lines = cred.read_text(encoding="utf-8").splitlines()
kept = [line for line in lines if "MINIHNS_PROVIDER" not in line]
print("[S6] 改写后 refs 行数 →", len(kept), "| 保留行：", kept)
cred.write_text("\n".join(kept) + "\n", encoding="utf-8")
status, seen = send_message(host, session_id, "ping 三")
print("[S6] 第 3 条消息（删掉 key）→", status, seen)

out, err = host.stop()
print("[S6] host stderr（末 10 行）↓")
print("\n".join(err.strip().splitlines()[-10:]))
print("[S6] 密钥值是否出现在 host stdout/stderr：",
      any(v in (out + err) for v in ("sk-uat-KEY1-aaaaaaaa", "sk-uat-KEY2-bbbbbbbb")))
server.shutdown()
