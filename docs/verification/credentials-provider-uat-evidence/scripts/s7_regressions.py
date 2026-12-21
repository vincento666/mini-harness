"""S7 回归：空 token `Bearer local`、预设缺密钥 400、resume 恢复 --api-key-file、显式文件缺失无条件失败。"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/workspace/uat-scratch")
from harness import (  # noqa: E402
    BIN, ROOT, Host, base_env, env_for, make_home, send_message, start_endpoint, write_v2,
)

server, base_url = start_endpoint()
print("[R-] 假端点:", base_url)

# ---------- R1：空 token 的本地 custom provider → Bearer local ----------
tmp = Path(tempfile.mkdtemp(prefix="uat-r1-"))
home, conf = make_home(tmp)
host = Host(env_for(home, conf))
print("[R1] ready:", host.wait_ready())
created = host.call("POST", "/providers", {"mode": "custom", "base_url": base_url, "model": "uat-model"})
print("[R1] 建 provider（无 token）→", created.status_code, created.text)
pid = created.json()["provider"]["id"]
sess = host.call("POST", "/sessions", {"provider_id": pid})
print("[R1] 建会话 →", sess.status_code, sess.text)
if sess.status_code == 201:
    status, seen = send_message(host, sess.json()["session_id"], "ping")
    print("[R1] 消息 →", status, seen)
out, err = host.stop()
print("[R1] host stderr:", err.strip().splitlines()[:4])

# ---------- R2：预设记录没有密钥 → 400 ----------
tmp = Path(tempfile.mkdtemp(prefix="uat-r2-"))
home, conf = make_home(tmp)
write_v2(conf, [{
    "id": "preset001", "mode": "preset", "preset": "deepseek", "provider": "deepseek",
    "base_url": base_url, "model": "uat-model", "proxy": "", "api_key_env": "DEEPSEEK_API_KEY",
}], "preset001")
host = Host(env_for(home, conf))
print("[R2] ready:", host.wait_ready())
resp = host.call("POST", "/sessions", {"provider_id": "preset001"})
print("[R2] 建会话 →", resp.status_code, resp.text)
out, err = host.stop()
print("[R2] 是否建了会话日志 →", sorted(p.name for p in (home / "sessions").glob("*")) if (home / "sessions").exists() else "无 sessions 目录")

# ---------- R3：resume 跨重启恢复 --api-key-file ----------
tmp = Path(tempfile.mkdtemp(prefix="uat-r3-"))
home, conf = make_home(tmp)
write_v2(conf, [{
    "id": "preset001", "mode": "preset", "preset": "deepseek", "provider": "deepseek",
    "base_url": base_url, "model": "uat-model", "proxy": "", "api_key_env": "DEEPSEEK_API_KEY",
}], "preset001")
key_file = tmp / "keys.env"
key_file.write_text("DEEPSEEK_API_KEY=sk-file-KEY-123456\n", encoding="utf-8")
host = Host(env_for(home, conf), extra_args=("--api-key-file", str(key_file)))
print("[R3] ready:", host.wait_ready())
sess = host.call("POST", "/sessions", {"provider_id": "preset001"})
print("[R3] 建会话（带 --api-key-file）→", sess.status_code, sess.text)
session_id = sess.json()["session_id"]
status, seen = send_message(host, session_id, "ping 一")
print("[R3] 第 1 条消息 →", status, seen)
start_events = (home / "sessions" / session_id / "events.jsonl")
if start_events.exists():
    for line in start_events.read_text(encoding="utf-8").splitlines():
        if '"session/start"' in line:
            import json as _json
            payload = _json.loads(line)
            data = payload.get("data", {})
            print("[R3] session/start 里的 api_key_file / api_key_env →",
                  data.get("api_key_file"), "/", data.get("api_key_env"))
out, err = host.stop()
print("[R3] host#1 已停")

host2 = Host(env_for(home, conf))
print("[R3] host#2 ready（不带 --api-key-file）:", host2.wait_ready())
resumed = host2.call("POST", f"/sessions/{session_id}/resume", None)
print("[R3] resume →", resumed.status_code, resumed.text[:300])
status, seen = send_message(host2, session_id, "ping 二")
print("[R3] resume 后消息 →", status, seen)
out2, err2 = host2.stop()

# ---------- R4：显式 --api-key-file 缺失 = 无条件失败 ----------
tmp = Path(tempfile.mkdtemp(prefix="uat-r4-"))
home = tmp / "home"
home.mkdir()
home.chmod(0o700)
env = base_env()
env["MINIHNS_HOME"] = str(home)
env["DEEPSEEK_API_KEY"] = "env-key-should-not-be-used-xxx"
proc = subprocess.run(
    [str(BIN), "run", "--provider", "deepseek", "-p", "hi", "--api-key-file", "/nonexistent-uat-keys"],
    cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120,
)
print("[R4] run exit →", proc.returncode)
print("[R4] stderr →", proc.stderr.strip()[:400])
log_dir = home / "sessions"
print("[R4] 是否建了会话日志 →", sorted(p.name for p in log_dir.glob("*")) if log_dir.exists() else "无 sessions 目录")

env_host = base_env()
env_host["MINIHNS_HOME"] = str(home)
env_host["MINIHNS_HOST_TOKEN"] = "uat-host-token-0123456789abcdef0123456789"
env_host["DEEPSEEK_API_KEY"] = "env-key-should-not-be-used-xxx"
proc2 = subprocess.run(
    [str(BIN), "host", "--http", "--port", "0", "--api-key-file", "/nonexistent-uat-keys"],
    cwd=str(ROOT), env=env_host, capture_output=True, text=True, timeout=60,
)
print("[R4] host exit →", proc2.returncode, "| stderr →", proc2.stderr.strip()[:300])

server.shutdown()
