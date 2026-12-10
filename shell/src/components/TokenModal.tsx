import { useState } from "react";
import { useAppStore } from "../stores/app";

export default function TokenModal() {
  const tokenInvalid = useAppStore((state) => state.tokenInvalid);
  const submitToken = useAppStore((state) => state.submitToken);
  const [value, setValue] = useState("");

  return (
    <div
      data-testid="token-modal"
      className="flex h-screen items-center justify-center bg-neutral-950 text-neutral-100"
    >
      <form
        className="w-80 space-y-4 rounded-lg border border-neutral-800 bg-neutral-900 p-6"
        onSubmit={(event) => {
          event.preventDefault();
          void submitToken(value);
        }}
      >
        <h1 className="text-base font-medium">访问令牌</h1>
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
          className="w-full rounded border border-neutral-700 bg-neutral-950 px-3 py-2 text-sm outline-none focus:border-neutral-500"
          placeholder="minihns web token"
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
