"""反馈建单：宿主代建 GitHub issue，PAT 只在本机（feedback-token design）。

三条硬约束：token 不进任何响应、不进日志、不写事件日志；台账先 `pending` 后终结，
失败也留记录；PAT 无效回 422 而不是 401（401 在壳侧是宿主登录失效）。
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

HOME_ENV = "MINIHNS_HOME"
DEFAULT_HOME_DIR = ".mini-harness"
TOKEN_FILE = "feedback-token"
LEDGER_FILE = "feedback-ledger.jsonl"

# 建单端点可覆盖：测试桩与企业版用；缺省是 GitHub 官方 API。
API_BASE_ENV = "MINIHNS_FEEDBACK_API"
DEFAULT_API_BASE = "https://api.github.com"
REPO = "vincento666/mini-harness"
DEFAULT_TITLE = "[UI] mini-harness 反馈"

BODY_LIMIT = 8000
TITLE_LIMIT = 120
REQUEST_TIMEOUT_SECONDS = 10.0
_REQUEST_FIELDS = frozenset({"title", "body", "token", "remember"})


@dataclass(frozen=True)
class FeedbackRequest:
    """一次反馈请求；`token` 是请求体里带的那份，空串表示「没带、用本机已存的」。"""

    title: str
    body: str
    token: str
    remember: bool


@dataclass(frozen=True)
class FeedbackError:
    """失败也是结果：HTTP 状态 + 错误码 + 可给人看的原因（不含 token）。"""

    status: int
    code: str
    detail: str


@dataclass(frozen=True)
class FeedbackCreated:
    issue_url: str
    issue_number: int


def home_dir(environ: Mapping[str, str]) -> Path:
    """`MINIHNS_HOME` 或 `~/.mini-harness`：token 与台账都落在这里。"""
    raw = environ.get(HOME_ENV)
    return Path(raw).expanduser() if raw else Path.home() / DEFAULT_HOME_DIR


def token_path(home: Path) -> Path:
    return home / TOKEN_FILE


def ledger_path(home: Path) -> Path:
    return home / LEDGER_FILE


def read_token(home: Path) -> str:
    """本机已存的 PAT；没有或读不出按没有处理（不猜、不报错）。"""
    try:
        return token_path(home).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def write_token(home: Path, token: str) -> None:
    """目录 0700、文件 0600、临时文件 + `os.replace` 原子替换；失败抛 `OSError`。"""
    home.mkdir(parents=True, exist_ok=True)
    _chmod(home, 0o700)
    temporary = home / f"{TOKEN_FILE}.tmp"
    temporary.write_text(token + "\n", encoding="utf-8")
    _chmod(temporary, 0o600)
    os.replace(temporary, token_path(home))


def append_ledger(home: Path, entry: dict[str, object]) -> None:
    """追加一行；权限 0600。写不进去由调用方决定是否吞掉（不阻断建单）。"""
    home.mkdir(parents=True, exist_ok=True)
    _chmod(home, 0o700)
    path = ledger_path(home)
    record = {"ts": datetime.now(UTC).isoformat(timespec="seconds"), **entry}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    _chmod(path, 0o600)


def parse_request(body: object) -> FeedbackRequest | FeedbackError:
    """请求体 → 一次反馈；字段白名单、长度夹取都在这里。"""
    if not isinstance(body, dict):
        return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
    unknown = set(body) - _REQUEST_FIELDS
    if unknown:
        return _error(
            400, "INVALID_ARGUMENT", f"请求体里有不认识的字段：{' / '.join(sorted(unknown))}"
        )
    for key in ("title", "body", "token"):
        if key in body and not isinstance(body[key], str):
            return _error(400, "INVALID_ARGUMENT", f"字段 {key} 必须是字符串")
    if "remember" in body and not isinstance(body["remember"], bool):
        return _error(400, "INVALID_ARGUMENT", "字段 remember 必须是布尔")
    raw_body = body.get("body", "")
    assert isinstance(raw_body, str)
    if raw_body.strip() == "":
        return _error(400, "INVALID_ARGUMENT", "反馈正文不能为空")
    if len(raw_body) > BODY_LIMIT:
        return _error(400, "INVALID_ARGUMENT", f"反馈正文超过 {BODY_LIMIT} 字")
    title = _text(body.get("title")).strip() or DEFAULT_TITLE
    if len(title) > TITLE_LIMIT:
        return _error(400, "INVALID_ARGUMENT", f"标题超过 {TITLE_LIMIT} 字")
    return FeedbackRequest(
        title=title,
        body=raw_body,
        token=_text(body.get("token")).strip(),
        remember=body.get("remember") is True,
    )


async def submit(
    request: FeedbackRequest,
    stored_token: str,
    *,
    home: Path,
    api_base: str,
) -> FeedbackCreated | FeedbackError:
    """先台账后调用：没 token、写盘失败、GitHub 拒绝都留下具体原因。"""
    token = request.token or stored_token
    if token == "":
        _record(home, request, status="failed", code="FEEDBACK_TOKEN_REQUIRED")
        return _error(
            400,
            "FEEDBACK_TOKEN_REQUIRED",
            "请填写反馈 token：fine-grained PAT，仅需 issues: write",
        )
    if request.remember:
        try:
            write_token(home, token)
        except OSError:
            _record(home, request, status="failed", code="FEEDBACK_TOKEN_WRITE_FAILED")
            return _error(
                500,
                "FEEDBACK_TOKEN_WRITE_FAILED",
                f"没能把 token 写到本机（{TOKEN_FILE}）：请检查目录权限后重试",
            )
    _record(home, request, status="pending")
    created, error = await _create_issue(request, token, api_base)
    if error is not None:
        _record(home, request, status="failed", code=error.code)
        return error
    assert created is not None
    _record(
        home,
        request,
        status="created",
        issue_url=created.issue_url,
        issue_number=created.issue_number,
    )
    return created


async def _create_issue(
    request: FeedbackRequest, token: str, api_base: str
) -> tuple[FeedbackCreated | None, FeedbackError | None]:
    """调 GitHub 建单；`trust_env=False`——环境变量里的代理对 harness 始终无效。"""
    url = f"{api_base.rstrip('/')}/repos/{REPO}/issues"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS, trust_env=False) as client:
            response = await client.post(
                url, headers=headers, json={"title": request.title, "body": request.body}
            )
    except httpx.HTTPError as failure:
        return None, _error(
            502,
            "FEEDBACK_UNREACHABLE",
            f"连不上 GitHub（{type(failure).__name__}）：请检查网络后重试",
        )
    if response.status_code in (401, 403):
        return None, _error(
            422,
            "FEEDBACK_TOKEN_INVALID",
            "反馈 token 无效或缺少 issues: write 权限：请换一个 fine-grained PAT 重试",
        )
    if response.status_code == 422:
        return None, _error(
            502, "FEEDBACK_REJECTED", f"GitHub 拒绝了这次反馈：{_message(response)}"
        )
    if response.status_code >= 400:
        return None, _error(
            502,
            "FEEDBACK_FAILED",
            f"GitHub 建单失败（HTTP {response.status_code}）：{_message(response)}",
        )
    payload = _json(response)
    issue_url = payload.get("html_url")
    issue_number = payload.get("number")
    if not isinstance(issue_url, str) or not isinstance(issue_number, int):
        return None, _error(502, "FEEDBACK_FAILED", "GitHub 回包里没有 issue 链接")
    return FeedbackCreated(issue_url=issue_url, issue_number=issue_number), None


def _message(response: httpx.Response) -> str:
    payload = _json(response)
    message = payload.get("message")
    return message if isinstance(message, str) and message != "" else "无说明"


def _json(response: httpx.Response) -> dict[str, object]:
    try:
        payload = response.json()
    except ValueError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _record(
    home: Path,
    request: FeedbackRequest,
    *,
    status: str,
    code: str = "",
    issue_url: str = "",
    issue_number: int = 0,
) -> None:
    """台账一行：正文只留长度与摘要，避免二次泄露；token 永不出现。"""
    entry: dict[str, object] = {
        "status": status,
        "title": request.title,
        "body_length": len(request.body),
        "body_digest": hashlib.sha256(request.body.encode("utf-8")).hexdigest()[:12],
    }
    if code != "":
        entry["code"] = code
    if issue_url != "":
        entry["issue_url"] = issue_url
    if issue_number != 0:
        entry["issue_number"] = issue_number
    try:
        append_ledger(home, entry)
    except OSError:
        # 台账写不进去只丢可观测的一半，不阻断建单（design 语义）。
        return


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _error(status: int, code: str, detail: str) -> FeedbackError:
    return FeedbackError(status=status, code=code, detail=detail)


def _chmod(path: Path, mode: int) -> None:
    try:
        path.chmod(mode)
    except OSError:
        # 平台或文件系统不支持时保持默认权限即可；判据在测试里按 POSIX 断。
        return
