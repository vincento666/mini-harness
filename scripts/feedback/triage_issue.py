#!/usr/bin/env python3
"""GitHub issue 的确定性分流：只打标签、发一条结构化评论。

不做代码修改、不建分支、不合并、不关闭 issue；`triage/accepted` 永远不由本脚本添加。
规格见 docs/design/0001-harness-self-evolution-loop.md §6-§7。
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common

COMMENT_MARKER = "<!-- harness-triage:v1 -->"
ALLOWED_LABELS = frozenset(
    {
        "feedback/user",
        "feedback/agent",
        "feedback/eval",
        "feedback/paper",
        "layer/kernel",
        "layer/scaffold",
        "layer/eval",
        "layer/process",
        "route/candidate",
        "route/needs-human",
        "route/out-of-scope",
        "research/needs-repro",
        "risk/security",
        "severity/blocker",
    }
)
LABEL_COLORS = {
    "feedback": "1d76db",
    "layer": "5319e7",
    "route": "0e8a16",
    "research": "fbca04",
    "risk": "b60205",
    "severity": "d93f0b",
}
SECURITY_WORDS = (
    "密钥",
    "secret",
    "token",
    "权限",
    "越权",
    "注入",
    "injection",
    "安全",
    "security",
    "泄露",
    "围栏",
    "fence",
    "approval",
    "审批",
)
BLOCKER_WORDS = ("崩溃", "crash", "数据丢失", "无法启动", "blocker", "阻塞", "p0", "挂死")
MAJOR_WORDS = ("错误", "失败", "异常", "不工作", "报错", "bug", "500", "超时")
NIT_WORDS = ("建议", "希望", "体验", "nit", "小问题", "文档")
RESEARCH_WORDS = ("arxiv", "论文", "paper", "复现", "方法", "benchmark 方法", "学术界")
EVAL_WORDS = ("评测", "eval", "benchmark", "基准", "trial", "任务集", "oracle", "验证集")
DOCS_WORDS = ("文档", "readme", "注释", "doc")
OUT_OF_SCOPE_WORDS = ("业务代码", "我的项目", "用户代码", "工作内容", "不是 harness", "需求没实现")
COMPONENT_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("context-compaction", ("压缩", "上下文", "context", "compaction", "窗口")),
    ("event-log", ("日志", "jsonl", "replay", "回放", "seq", "事件")),
    ("fences", ("围栏", "fence", "越界", "审批", "approval", "工作区")),
    ("provider", ("provider", "模型端点", "stream", "流式", "429", "endpoint")),
    ("skills", ("技能", "skill", "斜杠", "命令")),
    ("memory", ("记忆", "memory", "recall", "召回")),
    ("host-api", ("host", "http", "sse", "会话", "session")),
    ("tool-pipeline", ("工具", "tool", "并发", "超时", "timeout", "bash", "grep", "glob")),
    ("file-tools", ("read", "write", "edit", "文件工具", "路径")),
    ("eval", EVAL_WORDS),
    ("process", ("流程", "openspec", "change", "proposal", "门禁", "ci", "pr")),
    ("docs", DOCS_WORDS),
)


def _contains(text: str, words: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(word.lower() in lowered for word in words)


def _component(text: str) -> str:
    for component, words in COMPONENT_RULES:
        if _contains(text, words):
            return component
    return "unknown"


def _signal_text(title: str, body: str) -> str:
    """组件判断不看证据区，避免 sessions/*.jsonl 这类路径把问题误分到 event-log。"""
    kept: list[str] = []
    skip = False
    for line in body.splitlines():
        if line.startswith("### "):
            skip = any(word in line.lower() for word in ("证据", "evidence"))
            continue
        if skip or ".jsonl" in line or line.strip().startswith("证据"):
            continue
        kept.append(line)
    return f"{title}\n" + "\n".join(kept)


def _severity(text: str) -> str:
    if _contains(text, BLOCKER_WORDS):
        return "blocker"
    if _contains(text, MAJOR_WORDS):
        return "major"
    if _contains(text, NIT_WORDS):
        return "nit"
    return "minor"


def _kind(text: str) -> str:
    if _contains(text, RESEARCH_WORDS):
        return "research"
    if _contains(text, EVAL_WORDS):
        return "eval-gap"
    if _contains(text, DOCS_WORDS):
        return "docs"
    if _contains(text, ("建议", "希望", "缺少", "feature", "支持")):
        return "capability-gap"
    if "?" in text or "\uff1f" in text or _contains(text, ("怎么", "如何", "why")):
        return "question"
    return "bug"


def _clean(value: str, limit: int = 240) -> str:
    text = html.escape(" ".join(value.split()))
    return text.replace("|", "\\|")[:limit]


def _evidence_confidence(body: str) -> str:
    lowered = body.lower()
    if any(
        marker in lowered for marker in ("会话日志", "session", "pytest", "命令输出", "traceback")
    ):
        return "measured"
    return "inferred"


def classify(title: str, body: str, labels: list[str] | None = None) -> dict[str, Any]:
    labels = labels or []
    text = f"{title}\n{body}"
    signal = _signal_text(title, body)
    component = _component(signal)
    layer = common.default_scope(component)
    severity = _severity(text)
    kind = _kind(signal)
    security = _contains(text, SECURITY_WORDS)
    out_of_scope = _contains(text, OUT_OF_SCOPE_WORDS)
    research = kind == "research"

    if security or severity == "blocker":
        route = "needs-human"
    elif out_of_scope:
        route = "out-of-scope"
    elif research:
        route = "needs-repro"
    else:
        route = "candidate"

    plan_labels = {
        "feedback/agent" if "feedback/agent" in labels else "feedback/user",
        f"layer/{layer}"
        if layer in {"kernel", "scaffold", "eval", "process"}
        else "layer/scaffold",
    }
    if component != "unknown":
        plan_labels.add(f"component/{component}")
    if route == "candidate":
        plan_labels.add("route/candidate")
    elif route == "out-of-scope":
        plan_labels.add("route/out-of-scope")
    elif route == "needs-repro":
        plan_labels.add("research/needs-repro")
    else:
        plan_labels.add("route/needs-human")
    if security:
        plan_labels.add("risk/security")
    if severity == "blocker":
        plan_labels.add("severity/blocker")

    unknown = sorted(
        label
        for label in plan_labels
        if label not in ALLOWED_LABELS
        and not (label.startswith("component/") and label.split("/", 1)[1] in common.COMPONENTS)
    )
    if unknown:
        raise AssertionError(f"未登记的标签：{unknown}")
    if "triage/accepted" in plan_labels:
        raise AssertionError("workflow 不得自动接受候选")

    fingerprint = common.fingerprint(layer, component, f"{title} {body}"[:400])
    reason = _reason(component, security, severity, out_of_scope, research, route)
    return {
        "schema": "mini.feedback.triage.v1",
        "title": _clean(title, 120),
        "fingerprint": fingerprint,
        "dimensions": {
            "source": "agent-feedback" if "feedback/agent" in labels else "user-feedback",
            "layer": layer,
            "component": component,
            "kind": kind,
            "severity": severity,
            "confidence": _evidence_confidence(body),
            "route": route,
        },
        "labels": sorted(plan_labels),
        "reason": reason,
        "comment": _comment(component, layer, kind, severity, route, fingerprint, reason, security),
    }


def _reason(
    component: str,
    security: bool,
    severity: str,
    out_of_scope: bool,
    research: bool,
    route: str,
) -> str:
    if security:
        return "命中安全面词，强制人工判断；不自动进入候选"
    if severity == "blocker":
        return "严重度为 blocker，先人工确认影响面"
    if out_of_scope:
        return "疑似用户工作内容，不属于 harness 自身问题"
    if research:
        return "论文/方法类，先复现再谈改代码"
    if route == "candidate":
        return f"命中组件 {component} 的常规规则，作为候选待人审"
    return "规则未命中足够证据，转人工判层"


def _comment(
    component: str,
    layer: str,
    kind: str,
    severity: str,
    route: str,
    fingerprint: str,
    reason: str,
    security: bool,
) -> str:
    security_row = "| 安全面 | 是，需人工确认 |\n" if security else ""
    return (
        f"{COMMENT_MARKER}\n"
        "## 自动分类（草案，不是结论）\n\n"
        "| 维度 | 值 |\n"
        "|---|---|\n"
        f"| 层 / 组件 | {layer} / {component} |\n"
        f"| 类型 / 严重度 | {kind} / {severity} |\n"
        f"| 路由 | {route} |\n"
        f"| 指纹 | `{fingerprint}` |\n"
        f"{security_row}\n"
        f"**为什么这样分**：{reason}。\n\n"
        "**建议下一步**：18:00 汇总时与台账 `feedback.py stats` 合并；"
        "若确认，由人打 `triage/accepted`，再走 `scripts/new-change.sh`。\n\n"
        "> 本 workflow 只加标签与评论，不改代码、不建分支、不合并、不关闭 issue。"
        "合并权只在人。\n"
    )


class GitHub:
    def __init__(self, token: str, repo: str, api_url: str = "https://api.github.com") -> None:
        self.token = token
        self.repo = repo
        self.api_url = api_url.rstrip("/")

    def _request(self, method: str, path: str, payload: Any | None = None) -> Any:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            f"{self.api_url}{path}",
            method=method,
            data=data,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "mini-harness-feedback-triage",
            },
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            body = response.read()
        return json.loads(body) if body else {}

    def ensure_labels(self, names: list[str]) -> None:
        existing = {
            item["name"]
            for item in self._request("GET", f"/repos/{self.repo}/labels?per_page=100")
            if isinstance(item, dict) and "name" in item
        }
        for name in names:
            if name in existing:
                continue
            color = LABEL_COLORS.get(name.split("/", 1)[0], "ededed")
            self._request(
                "POST",
                f"/repos/{self.repo}/labels",
                {"name": name, "color": color, "description": "harness feedback triage"},
            )

    def has_comment(self, number: int) -> bool:
        comments = self._request("GET", f"/repos/{self.repo}/issues/{number}/comments?per_page=100")
        return any(COMMENT_MARKER in str(item.get("body", "")) for item in comments)

    def apply(self, number: int, plan: dict[str, Any]) -> None:
        labels = list(plan["labels"])
        self.ensure_labels(labels)
        self._request(
            "POST",
            f"/repos/{self.repo}/issues/{number}/labels",
            {"labels": labels},
        )
        if not self.has_comment(number):
            self._request(
                "POST",
                f"/repos/{self.repo}/issues/{number}/comments",
                {"body": plan["comment"]},
            )


def _from_event(path: Path) -> tuple[str, int, str, str, list[str]]:
    event = json.loads(path.read_text(encoding="utf-8"))
    issue = event.get("issue")
    if not isinstance(issue, dict):
        raise SystemExit("事件里没有 issue（PR 事件不走本流程）")
    repository = event.get("repository", {})
    repo = str(repository.get("full_name", ""))
    number = int(issue.get("number", 0))
    title = str(issue.get("title", ""))
    body = str(issue.get("body") or "")
    labels = [
        str(item.get("name", ""))
        for item in issue.get("labels", [])
        if isinstance(item, dict) and item.get("name")
    ]
    if not repo or not number:
        raise SystemExit("事件里缺 repository.full_name 或 issue.number")
    return repo, number, title, body, labels


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="issue 分流（只打标签/评论）")
    parser.add_argument("--event", type=Path, help="GitHub issue 事件 JSON")
    parser.add_argument("--title", default="")
    parser.add_argument("--body", default="")
    parser.add_argument("--labels", default="", help="逗号分隔的现有标签")
    parser.add_argument("--number", type=int, default=0)
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    parser.add_argument(
        "--api-url", default=os.environ.get("GITHUB_API_URL", "https://api.github.com")
    )
    parser.add_argument("--apply", action="store_true", help="真正调用 GitHub API")
    args = parser.parse_args(argv)

    if args.event:
        repo, number, title, body, labels = _from_event(args.event)
    else:
        repo, number, title, body = args.repo, args.number, args.title, args.body
        labels = [item.strip() for item in args.labels.split(",") if item.strip()]
    if not title:
        print("缺 --title 或事件里的 issue.title", file=sys.stderr)
        return 2

    plan = classify(title, body, labels)
    if not args.apply:
        print(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    if not repo or not number or not args.token:
        print("--apply 需要 repo、issue number 与 GITHUB_TOKEN", file=sys.stderr)
        return 2
    try:
        github = GitHub(args.token, repo, args.api_url)
        github.apply(number, plan)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        print(f"GitHub API {error.code}：{detail}", file=sys.stderr)
        return 1
    except urllib.error.URLError as error:
        print(f"GitHub API 不可达：{error}", file=sys.stderr)
        return 1
    print(
        json.dumps({"applied": True, "issue": number, **plan}, ensure_ascii=False, sort_keys=True)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
