import { useState } from "react";
import { useAppStore } from "../stores/app";

export default function TokenModal() {
  const tokenInvalid = useAppStore((state) => state.tokenInvalid);
  const submitToken = useAppStore((state) => state.submitToken);
  const [value, setValue] = useState("");

  return (
    <div
      data-testid="token-modal"
      className="flex h-screen items-center justify-center bg-surface text-fg"
    >
      <form
        className="w-80 space-y-4 rounded-lg border border-neutral-800 bg-surface-raised p-6"
        onSubmit={(event) => {
          event.preventDefault();
          void submitToken(value);
        }}
      >
        <h1 className="text-base font-medium">访问令牌</h1>
        <p className="text-sm text-fg-muted">
          输入启动服务时设置的访问令牌，用于确认你有权限打开这个工作台。
        </p>
        {tokenInvalid ? (
          <p data-testid="token-invalid" className="text-sm text-red-400">
            令牌无效，请重新输入
          </p>
        ) : null}
        <input
          data-testid="token-input"
          type="password"
          autoFocus
          value={value}
          onChange={(event) => setValue(event.target.value)}
          className="w-full rounded border border-line-strong bg-surface px-3 py-2 text-sm focus:border-neutral-500"
          placeholder="访问令牌"
        />
        <button
          data-testid="token-submit"
          type="submit"
          disabled={value.trim() === ""}
          className="w-full rounded bg-neutral-100 px-3 py-2 text-sm font-medium text-neutral-900 disabled:opacity-40"
        >
          连接
        </button>
      </form>
    </div>
  );
}
