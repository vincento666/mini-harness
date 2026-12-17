/** 意见反馈弹窗：正文 + 反馈 token；token 只随请求到宿主，不落 localStorage、提交后立即清空。 */
import { useEffect, useState, type FormEvent } from "react";
import { getFeedbackConfig, sendFeedback } from "../runtime/controller";
import type { FeedbackCreated } from "../runtime/types";
import Dialog from "./Dialog";

interface Props {
  onClose: () => void;
}

const TOKEN_HELP =
  "用 GitHub fine-grained PAT，仅需 issues: write 权限；只保存在本机（~/.mini-harness/feedback-token），不会写进日志或响应。";

/** 宿主错误信封是 `CODE: detail`：界面只留 detail，读不出来才用兜底文案。 */
function readable(message: string, fallback: string): string {
  const matched = /^[A-Z][A-Z0-9_]*:\s*(.*)$/.exec(message);
  const detail = (matched === null ? message : matched[1]!).trim();
  return detail === "" ? fallback : detail;
}

export default function FeedbackDialog({ onClose }: Props) {
  const [configured, setConfigured] = useState<boolean | null>(null);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [token, setToken] = useState("");
  const [remember, setRemember] = useState(false);
  const [busy, setBusy] = useState(false);
  const [created, setCreated] = useState<FeedbackCreated | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    void getFeedbackConfig()
      .then((config) => {
        if (alive) setConfigured(config.configured);
      })
      .catch(() => {
        // 读不到配置按「未配置」处理：宁可要求填一次，也不让人以为本机已经存过。
        if (alive) setConfigured(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const needsToken = configured === false && token.trim() === "";
  const blocked = busy || configured === null || body.trim() === "" || needsToken;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (blocked) return;
    setBusy(true);
    setError(null);
    const typed = token.trim();
    // 提交即清空：成功与失败都不让 token 留在组件状态里。
    setToken("");
    try {
      const result = await sendFeedback({
        title: title.trim() === "" ? undefined : title.trim(),
        body,
        token: typed === "" ? undefined : typed,
        remember,
      });
      setCreated(result);
    } catch (failure) {
      setError(readable(failure instanceof Error ? failure.message : "", "提交失败，请重试"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog labelId="feedback-title" testId="feedback-dialog" onClose={onClose}>
      <h2 id="feedback-title" className="text-sm font-medium text-fg">
        意见反馈
      </h2>
      {created === null ? (
        <form className="mt-3 space-y-3" onSubmit={(event) => void submit(event)}>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">标题（可选）</span>
            <input
              data-testid="feedback-title-input"
              className="input w-full"
              value={title}
              placeholder="[UI] mini-harness 反馈"
              onChange={(event) => setTitle(event.target.value)}
            />
          </label>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">问题描述</span>
            <textarea
              data-testid="feedback-body"
              className="input w-full"
              rows={5}
              value={body}
              placeholder="发生了什么、期望是什么；有复现步骤更好"
              onChange={(event) => setBody(event.target.value)}
            />
          </label>
          <label className="block space-y-1">
            <span data-testid="feedback-token-label" className="text-xs text-fg-secondary">
              {configured === true ? "反馈 token（已配置，可替换）" : "反馈 token（必填）"}
            </span>
            <input
              data-testid="feedback-token"
              type="password"
              autoComplete="off"
              className="input w-full"
              value={token}
              placeholder={
                configured === true ? "已配置，可替换（留空沿用）" : "github_pat_…"
              }
              onChange={(event) => setToken(event.target.value)}
            />
          </label>
          <label className="flex items-start gap-2 text-xs text-fg-secondary">
            <input
              data-testid="feedback-remember"
              type="checkbox"
              checked={remember}
              onChange={(event) => setRemember(event.target.checked)}
            />
            <span>记住到本机（0600）</span>
          </label>
          <p data-testid="feedback-token-help" className="text-xs text-fg-muted">
            {TOKEN_HELP}
          </p>
          {error === null ? null : (
            <p data-testid="feedback-error" className="text-xs text-red-400">
              {error}
            </p>
          )}
          <div className="flex items-center justify-end gap-2">
            <button type="button" className="btn ghost sm" onClick={onClose}>
              取消
            </button>
            <button
              data-testid="feedback-submit"
              type="submit"
              className="btn primary sm"
              disabled={blocked}
            >
              {busy ? "提交中…" : "提交反馈"}
            </button>
          </div>
        </form>
      ) : (
        <div className="mt-3 space-y-3">
          <p data-testid="feedback-created" className="text-xs text-fg-secondary">
            已提交，issue 已建好：
          </p>
          <a
            data-testid="feedback-issue-link"
            className="block break-all text-xs text-fg underline"
            href={created.issue_url}
            target="_blank"
            rel="noopener noreferrer"
          >
            {created.issue_url}
          </a>
          <div className="flex justify-end">
            <button type="button" className="btn primary sm" onClick={onClose}>
              关闭
            </button>
          </div>
        </div>
      )}
    </Dialog>
  );
}
