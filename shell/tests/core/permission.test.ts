import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { currentPermission, modeOf, permissionLabel } from "../../src/core/permission";

function record(
  type: string,
  seq: number,
  payload: Record<string, unknown> = {},
  sessionId = "0123456789abcdef",
): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: sessionId,
    seq,
    ts: "2026-12-13T00:00:00Z",
    payload,
  };
}

describe("currentPermission", () => {
  it("取最后一条带 approval 的 turn/start", () => {
    const records = [
      record("session/start", 1, { sandbox: "workspace-write", approval: "ask" }),
      record("turn/start", 2, { turn_id: "s1", sandbox: "workspace-write", approval: "ask" }),
      record("turn/start", 9, { turn_id: "s2", sandbox: "read-only", approval: "ask" }),
    ];

    expect(currentPermission(records)).toEqual({ sandbox: "read-only", approval: "ask" });
  });

  it("旧日志没有权限字段时回落 session/start", () => {
    const records = [
      record("session/start", 1, { sandbox: "workspace-write", approval: "ask" }),
      record("turn/start", 2, { turn_id: "s1" }),
    ];

    expect(currentPermission(records)).toEqual({ sandbox: "workspace-write", approval: "ask" });
  });

  it("两处都没有时返回 null，不伪造默认", () => {
    expect(currentPermission([record("session/start", 1, {})])).toBeNull();
    expect(currentPermission([])).toBeNull();
  });
});

describe("modeOf", () => {
  it("三种标准组合各映射到一个模式", () => {
    expect(modeOf("read-only", "ask")).toBe("readonly");
    expect(modeOf("workspace-write", "ask")).toBe("standard");
    expect(modeOf("danger-full-access", "auto")).toBe("full");
  });

  it("其它组合是 custom", () => {
    expect(modeOf("read-only", "auto")).toBe("custom");
    expect(modeOf("danger-full-access", "ask")).toBe("custom");
  });
});

describe("permissionLabel", () => {
  it("标准模式给模式名", () => {
    expect(permissionLabel({ sandbox: "read-only", approval: "ask" })).toBe("只读");
    expect(permissionLabel({ sandbox: "workspace-write", approval: "ask" })).toBe("工作区可写");
    expect(permissionLabel({ sandbox: "danger-full-access", approval: "auto" })).toBe("完全访问");
  });

  it("custom 给两条轴的名字，缺失时给破折号", () => {
    expect(permissionLabel({ sandbox: "read-only", approval: "auto" })).toBe(
      "只读 · 自动批准",
    );
    expect(permissionLabel(null)).toBe("—");
  });
});
