import { describe, expect, it } from "vitest";
import {
  classifyCreateError,
  groupSessions,
  normalizePath,
  planSessionBody,
  removeWorkspace,
  sliceGroup,
  upsertWorkspace,
  workspaceForSession,
  type PlanCapabilities,
  type PlanSettings,
  type SessionLike,
  type Workspace,
  type WorkspaceState,
} from "../../src/core/workspaces";

function workspace(overrides: Partial<Workspace> = {}): Workspace {
  return {
    id: "w1",
    path: "/w/a",
    title: "A",
    defaults: { preset: "standard" },
    createdAt: "2026-12-13T00:00:00.000Z",
    ...overrides,
  };
}

function state(overrides: Partial<WorkspaceState> = {}): WorkspaceState {
  return { version: 1, workspaces: [], order: [], ...overrides };
}

describe("normalizePath", () => {
  it("去掉首尾空白与尾斜杠", () => {
    expect(normalizePath("  /w/a/  ")).toBe("/w/a");
  });

  it("根路径保留单个斜杠", () => {
    expect(normalizePath("/")).toBe("/");
    expect(normalizePath("///")).toBe("/");
  });

  it("相对路径返回 null", () => {
    expect(normalizePath("./work")).toBeNull();
    expect(normalizePath("work")).toBeNull();
    expect(normalizePath("")).toBeNull();
    expect(normalizePath("   ")).toBeNull();
  });

  it("绝不解析 . 与 ..", () => {
    expect(normalizePath("/w/./a/../b")).toBe("/w/./a/../b");
  });
});

describe("upsertWorkspace", () => {
  it("不同路径新增并追加 order", () => {
    const next = upsertWorkspace(state(), workspace());
    expect(next.workspaces).toHaveLength(1);
    expect(next.order).toEqual(["w1"]);
  });

  it("同路径保留 id 与 createdAt，标题更新", () => {
    const base = state({ workspaces: [workspace()], order: ["w1"] });
    const next = upsertWorkspace(
      base,
      workspace({ id: "w2", path: "/w/a/", title: "改名", createdAt: "2026-12-14T00:00:00.000Z" }),
    );
    expect(next.workspaces).toHaveLength(1);
    expect(next.workspaces[0]?.id).toBe("w1");
    expect(next.workspaces[0]?.createdAt).toBe("2026-12-13T00:00:00.000Z");
    expect(next.workspaces[0]?.title).toBe("改名");
  });

  it("按键合并 defaults：未出现的键保留", () => {
    const existing = workspace({ defaults: { preset: "standard", max_steps: 8, provider: "mock" } });
    const base = state({ workspaces: [existing], order: ["w1"] });
    const next = upsertWorkspace(base, workspace({ id: "w2", defaults: { preset: "readonly" } }));
    expect(next.workspaces[0]?.defaults).toEqual({
      preset: "readonly",
      max_steps: 8,
      provider: "mock",
    });
  });

  it("同路径用另一个 id 更新时 order 不变", () => {
    const base = state({ workspaces: [workspace()], order: ["w1"] });
    const next = upsertWorkspace(base, workspace({ id: "w2", path: "/w/a" }));
    expect(next.order).toEqual(["w1"]);
  });
});

describe("removeWorkspace", () => {
  it("移除工作区并从 order 删除", () => {
    const base = state({
      workspaces: [workspace(), workspace({ id: "w2", path: "/w/b" })],
      order: ["w1", "w2"],
    });
    const next = removeWorkspace(base, "w1");
    expect(next.workspaces.map((item) => item.id)).toEqual(["w2"]);
    expect(next.order).toEqual(["w2"]);
  });

  it("清掉指向它的 lastSelectedWorkspaceId", () => {
    const base = state({
      workspaces: [workspace()],
      order: ["w1"],
      lastSelectedWorkspaceId: "w1",
    });
    expect(removeWorkspace(base, "w1").lastSelectedWorkspaceId).toBeUndefined();
  });
});

describe("planSessionBody", () => {
  const settings: PlanSettings = {
    profiles: [
      {
        name: "默认",
        provider: "mock",
        model: "m1",
        base_url: "http://localhost",
        api_key_env: "MOCK_KEY",
        proxy: "",
      },
    ],
    defaults: { preset: "standard", max_steps: 8, window: 1000, reserve: 100 },
  };

  const bothAllowed: PlanCapabilities = {
    allow_danger_full_access: true,
    allow_auto_approval: true,
  };

  it("目标为 null 且未配默认目录时没有 workspace 键，字段来自全局默认", () => {
    const plan = planSessionBody(null, settings, bothAllowed);
    expect(plan.body).toEqual({
      sandbox: "workspace-write",
      approval: "ask",
      provider: "mock",
      model: "m1",
      base_url: "http://localhost",
      api_key_env: "MOCK_KEY",
      max_steps: 8,
      window: 1000,
      reserve: 100,
    });
    expect("workspace" in plan.body).toBe(false);
    expect(plan.fallbackReason).toBeNull();
  });

  it("联网权限来自全局默认，工作区可覆盖；都没给时不传键", () => {
    expect("network_access" in planSessionBody(null, settings, bothAllowed).body).toBe(false);

    const withNetwork: PlanSettings = {
      ...settings,
      defaults: { ...settings.defaults, network_access: false },
    };
    expect(planSessionBody(null, withNetwork, bothAllowed).body.network_access).toBe(false);

    const target = workspace({ defaults: { preset: "standard", network_access: true } });
    expect(planSessionBody(target, withNetwork, bothAllowed).body.network_access).toBe(true);
  });

  it("目标为 null 时用 settings.defaults.workspace（未分组默认目录生效）", () => {
    const withDefault: PlanSettings = {
      ...settings,
      defaults: { ...settings.defaults, workspace: "  /w/default/  " },
    };
    const plan = planSessionBody(null, withDefault, bothAllowed);
    expect(plan.body.workspace).toBe("/w/default");
  });

  it("工作区覆盖全局默认，缺键回落", () => {
    const target = workspace({
      path: "/w/b",
      defaults: { preset: "readonly", model: "m2", max_steps: 3 },
    });
    const plan = planSessionBody(target, settings, bothAllowed);
    expect(plan.body).toEqual({
      sandbox: "read-only",
      approval: "ask",
      provider: "mock",
      model: "m2",
      base_url: "http://localhost",
      api_key_env: "MOCK_KEY",
      max_steps: 3,
      window: 1000,
      reserve: 100,
      workspace: "/w/b",
    });
  });

  it("工作区可按名字选用 profile，空字段不出现", () => {
    const named: PlanSettings = {
      profiles: [
        { name: "a", provider: "mock", model: "", base_url: "", api_key_env: "", proxy: "" },
        { name: "b", provider: "deepseek", model: "d", base_url: "", api_key_env: "", proxy: "" },
      ],
      defaults: { preset: "standard" },
    };
    const plan = planSessionBody(
      workspace({ defaults: { preset: "standard", profile: "b" } }),
      named,
      bothAllowed,
    );
    expect(plan.body.provider).toBe("deepseek");
    expect(plan.body.model).toBe("d");
    expect("base_url" in plan.body).toBe(false);
  });

  it("fixture 与 append_system_prompt 只来自工作区", () => {
    const plan = planSessionBody(
      workspace({
        defaults: {
          preset: "standard",
          fixture: "a.json",
          append_system_prompt: "追加",
        },
      }),
      settings,
      bothAllowed,
    );
    expect(plan.body.fixture).toBe("a.json");
    expect(plan.body.append_system_prompt).toBe("追加");
  });

  it("完全访问在 capabilities 未双开时回落标准并给原因", () => {
    const target = workspace({ defaults: { preset: "full" } });
    const plan = planSessionBody(target, settings, {
      allow_danger_full_access: true,
      allow_auto_approval: false,
    });
    expect(plan.body.sandbox).toBe("workspace-write");
    expect(plan.body.approval).toBe("ask");
    // 文案要指名缺的那个开关，不能只说「服务端未开放」。
    expect(plan.fallbackReason).toContain("--allow-auto-approval");
    expect(plan.fallbackReason).not.toContain("--allow-danger-full-access");
  });

  it("capabilities 为 null 时完全访问同样回落", () => {
    const plan = planSessionBody(workspace({ defaults: { preset: "full" } }), settings, null);
    expect(plan.body.sandbox).toBe("workspace-write");
    expect(plan.fallbackReason).toContain("尚未读到");
  });

  it("window / reserve 取工作区 → 选中档案 → 全局默认", () => {
    const withProfile: PlanSettings = {
      profiles: [
        {
          name: "带窗口",
          provider: "deepseek",
          model: "deepseek-chat",
          base_url: "https://api.deepseek.com",
          api_key_env: "DEEPSEEK_API_KEY",
          proxy: "",
          window: 32000,
          reserve: 2048,
        },
      ],
      defaults: { preset: "standard", window: 128000, reserve: 8192 },
    };

    const fromProfile = planSessionBody(null, withProfile, bothAllowed);
    expect(fromProfile.body.window).toBe(32000);
    expect(fromProfile.body.reserve).toBe(2048);

    const fromWorkspace = planSessionBody(
      workspace({ defaults: { preset: "standard", window: 8000 } }),
      withProfile,
      bothAllowed,
    );
    expect(fromWorkspace.body.window).toBe(8000);
    expect(fromWorkspace.body.reserve).toBe(2048);
  });

  it("档案不带窗口时回落到全局默认", () => {
    const plan = planSessionBody(
      null,
      {
        profiles: [
          { name: "a", provider: "mock", model: "m", base_url: "", api_key_env: "", proxy: "" },
        ],
        defaults: { preset: "standard", window: 128000, reserve: 8192 },
      },
      bothAllowed,
    );
    expect(plan.body.window).toBe(128000);
    expect(plan.body.reserve).toBe(8192);
  });

  it("capabilities 双开时完全访问照常展开", () => {
    const plan = planSessionBody(
      workspace({ defaults: { preset: "full" } }),
      settings,
      bothAllowed,
    );
    expect(plan.body.sandbox).toBe("danger-full-access");
    expect(plan.body.approval).toBe("auto");
    expect(plan.fallbackReason).toBeNull();
  });

  it("有宿主 provider 时只传 provider_id，不再传端点四项", () => {
    const plan = planSessionBody(
      null,
      {
        profiles: [
          {
            name: "旧档案",
            provider: "deepseek",
            model: "old-model",
            base_url: "https://old",
            api_key_env: "OLD_KEY",
            proxy: "http://proxy",
          },
        ],
        default_provider_id: "p-1",
        defaults: { preset: "standard" },
      },
      bothAllowed,
    );
    expect(plan.body.provider_id).toBe("p-1");
    expect(plan.body.provider).toBeUndefined();
    expect(plan.body.model).toBeUndefined();
    expect(plan.body.base_url).toBeUndefined();
    expect(plan.body.api_key_env).toBeUndefined();
    expect(plan.body.proxy).toBeUndefined();
  });
});

describe("classifyCreateError", () => {
  it("解析既有的 CODE: detail 形态", () => {
    const result = classifyCreateError("INVALID_ARGUMENT: workspace 不可切换");
    expect(result.code).toBe("INVALID_ARGUMENT");
    expect(result.human).toContain("workspace 不可切换");
  });

  it("未知码归 UNKNOWN", () => {
    expect(classifyCreateError("boom").code).toBe("UNKNOWN");
    expect(classifyCreateError("UNKNOWN_THING: x").code).toBe("UNKNOWN_THING");
  });
});

function session(
  id: string,
  workspace: string,
  createdAt: string,
  depth = 0,
): SessionLike {
  return {
    session_id: id,
    title: id,
    status: "idle",
    workspace,
    created_at: createdAt,
    depth,
  };
}

describe("groupSessions", () => {
  const base = state({
    workspaces: [workspace(), workspace({ id: "w2", path: "/w/b", title: "B" })],
    order: ["w2", "w1"],
  });

  it("按 order 排序工作区，「未分组」恒在末", () => {
    const groups = groupSessions(
      [
        session("s1", "/w/a", "2026-12-13T01:00:00Z"),
        session("s2", "/w/b/", "2026-12-13T02:00:00Z"),
        session("s3", "/elsewhere", "2026-12-13T03:00:00Z"),
      ],
      base,
    );
    expect(groups.map((group) => group.key)).toEqual(["w2", "w1", "ungrouped"]);
    expect(groups.map((group) => group.path)).toEqual(["/w/b", "/w/a", null]);
    expect(groups[2]?.title).toBe("未分组");
  });

  it("全局默认不占工作区位：「未分组」恒在末，无会话时也保留组头", () => {
    const groups = groupSessions([], base);
    expect(groups.map((group) => group.key)).toEqual(["w2", "w1", "ungrouped"]);
    expect(groups.at(-1)?.items).toEqual([]);
  });

  it("过滤子会话，组内按 created_at 倒序", () => {
    const groups = groupSessions(
      [
        session("old", "/w/a", "2026-12-13T01:00:00Z"),
        session("new", "/w/a", "2026-12-13T05:00:00Z"),
        session("child", "/w/a", "2026-12-13T06:00:00Z", 1),
      ],
      base,
    );
    const a = groups.find((group) => group.key === "w1");
    expect(a?.items.map((item) => item.session_id)).toEqual(["new", "old"]);
    expect(a?.total).toBe(2);
  });

  it("没有 workspace 字段的会话也归「未分组」", () => {
    const groups = groupSessions([session("s1", "", "2026-12-13T01:00:00Z")], base);
    expect(groups.at(-1)?.key).toBe("ungrouped");
    expect(groups.at(-1)?.items).toHaveLength(1);
  });
});

describe("sliceGroup", () => {
  it("纯切片，不改原数组", () => {
    const items = [1, 2, 3, 4, 5, 6, 7];
    expect(sliceGroup(items, 5)).toEqual([1, 2, 3, 4, 5]);
    expect(items).toHaveLength(7);
  });
});

describe("workspaceForSession", () => {
  it("按规范化 path 匹配", () => {
    const base = state({ workspaces: [workspace()], order: ["w1"] });
    expect(workspaceForSession(base, "/w/a/")?.id).toBe("w1");
  });

  it("不匹配返回 null", () => {
    const base = state({ workspaces: [workspace()], order: ["w1"] });
    expect(workspaceForSession(base, "/other")).toBeNull();
    expect(workspaceForSession(base, "")).toBeNull();
  });
});
