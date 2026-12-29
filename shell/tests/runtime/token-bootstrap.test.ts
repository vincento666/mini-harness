// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest";
import { TOKEN_KEY, readToken } from "../../src/runtime/http";

describe("便携包的一次性令牌引导", () => {
  beforeEach(() => {
    localStorage.clear();
    window.history.replaceState(null, "", "/");
  });

  it("从 #token= 写入 localStorage 并从地址栏抹掉", () => {
    window.history.replaceState(null, "", "/#token=portable-token-123");
    expect(readToken()).toBe("portable-token-123");
    expect(localStorage.getItem(TOKEN_KEY)).toBe("portable-token-123");
    expect(window.location.hash).toBe("");
    // fragment 只消费一次；之后照旧读 localStorage。
    expect(readToken()).toBe("portable-token-123");
  });

  it("已有 localStorage 且没有 fragment 时照旧", () => {
    localStorage.setItem(TOKEN_KEY, "stored-token");
    expect(readToken()).toBe("stored-token");
  });

  it("空 fragment 不写入空令牌", () => {
    window.history.replaceState(null, "", "/#token=");
    expect(readToken()).toBeNull();
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
  });
});
