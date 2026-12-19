// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import SettingsPanel from "../../src/components/SettingsPanel";
import { useAppStore } from "../../src/stores/app";

const REVIEW = {
  name: "review",
  description: "代码评审",
  source: "/w/.mini-harness/skills/review/SKILL.md",
  layer: "project",
  enabled: true,
};

const TDD = {
  name: "tdd",
  description: "先写判据",
  source: "/w/.mini-harness/skills/tdd/SKILL.md",
  layer: "user",
  enabled: false,
};

const CREATOR = {
  name: "skill-creator",
  description: "创作技能",
  source: "/pkg/builtin_skills/skill-creator/SKILL.md",
  layer: "bundled",
  enabled: true,
};

interface Call {
  url: string;
  method: string;
  body: unknown;
  headers: Record<string, string>;
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

/** 记录 `/api` 调用并按路径分派响应；判据钉「请求次数 + 方法 + 体」。 */
function stubFetch(handler: (url: string, init: RequestInit) => Response): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((input: string, init: RequestInit = {}) => {
      calls.push({
        url: input,
        method: init.method ?? "GET",
        body:
          init.body instanceof File
            ? init.body
            : typeof init.body === "string"
              ? JSON.parse(init.body)
              : null,
        headers: Object.fromEntries(new Headers(init.headers).entries()),
      });
      return Promise.resolve(handler(input, init));
    }),
  );
  return calls;
}

function reset(): void {
  cleanup();
  vi.unstubAllGlobals();
  useAppStore.setState({ skills: [], skillsLoading: false, skillsError: null });
}

describe("设置里的技能页", () => {
  afterEach(reset);

  it("切到技能页才拉一次列表，并出现在设置 tab 里", async () => {
    useAppStore.setState({ skills: [], skillsLoading: false, skillsError: null });
    const calls = stubFetch(() => json({ skills: [REVIEW, TDD] }));

    render(<SettingsPanel />);

    expect(screen.getByTestId("settings-tab-skills")).toHaveTextContent("技能");
    expect(screen.getByTestId("settings-skills")).toHaveAttribute("hidden");
    // 打开设置本身不扫盘：没切到技能页前不发请求。
    expect(calls).toHaveLength(0);

    fireEvent.click(screen.getByTestId("settings-tab-skills"));

    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]).toMatchObject({ url: "/api/skills", method: "GET" });
    expect(screen.getByTestId("settings-skills")).not.toHaveAttribute("hidden");
    const rows = screen.getAllByTestId("skill-row");
    expect(rows).toHaveLength(2);
    expect(screen.getAllByTestId("skill-name").map((node) => node.textContent)).toEqual([
      "review",
      "tdd",
    ]);
    expect(screen.getAllByTestId("skill-source")[0]).toHaveTextContent(REVIEW.source);
    expect(screen.getByText("代码评审")).toBeInTheDocument();
    const toggles = screen.getAllByTestId("skill-toggle") as HTMLInputElement[];
    expect(toggles[0].checked).toBe(true);
    expect(toggles[1].checked).toBe(false);
  });

  it("切换开关发一次 PATCH，用响应更新该行且不重拉整表", async () => {
    const calls = stubFetch((_url, init) => {
      if (init.method === "PATCH") {
        return json({ skill: { ...REVIEW, enabled: false } });
      }
      return json({ skills: [REVIEW, TDD] });
    });

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));
    await waitFor(() => expect(calls).toHaveLength(1));

    fireEvent.click(screen.getAllByTestId("skill-toggle")[0]);

    await waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[1]).toMatchObject({
      url: "/api/skills/review",
      method: "PATCH",
      body: { enabled: false },
    });
    await waitFor(() =>
      expect((screen.getAllByTestId("skill-toggle")[0] as HTMLInputElement).checked).toBe(false),
    );
    // 成功后不重拉整表：调用序列里只有一次 GET。
    expect(calls.filter((call) => call.method === "GET")).toHaveLength(1);
  });

  it("PATCH 失败保留原勾选态并显示错误", async () => {
    stubFetch((_url, init) => {
      if (init.method === "PATCH") {
        return json({ error: { code: "SKILL_NOT_FOUND", detail: "没有技能 review" } }, 404);
      }
      return json({ skills: [REVIEW] });
    });

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));
    await waitFor(() => expect(screen.getAllByTestId("skill-row")).toHaveLength(1));

    fireEvent.click(screen.getAllByTestId("skill-toggle")[0]);

    await waitFor(() =>
      expect(screen.getByTestId("skills-error")).toHaveTextContent("SKILL_NOT_FOUND"),
    );
    expect((screen.getAllByTestId("skill-toggle")[0] as HTMLInputElement).checked).toBe(true);
    expect(screen.getByTestId("skills-rescan")).toBeEnabled();
  });

  it("重新扫描再发一次 GET，新条目立即出现", async () => {
    let listed = [REVIEW];
    const calls = stubFetch(() => json({ skills: listed }));

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));
    await waitFor(() => expect(screen.getAllByTestId("skill-row")).toHaveLength(1));

    listed = [REVIEW, TDD];
    fireEvent.click(screen.getByTestId("skills-rescan"));

    await waitFor(() => expect(screen.getAllByTestId("skill-row")).toHaveLength(2));
    expect(calls.filter((call) => call.method === "GET")).toHaveLength(2);
    expect(screen.getAllByTestId("skill-name")[1]).toHaveTextContent("tdd");
  });

  it("空列表是空态，不是错误", async () => {
    stubFetch(() => json({ skills: [] }));

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));

    await waitFor(() => expect(screen.getByTestId("skills-empty")).toBeInTheDocument());
    expect(screen.queryByTestId("skills-error")).toBeNull();
    expect(screen.getByTestId("skills-count")).toHaveTextContent("0 个技能");
  });

  it("按层徽标标出内置 / 项目 / 用户", async () => {
    stubFetch(() => json({ skills: [CREATOR, REVIEW, TDD] }));

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));

    await waitFor(() => expect(screen.getAllByTestId("skill-row")).toHaveLength(3));
    expect(screen.getAllByTestId("skill-layer").map((node) => node.textContent)).toEqual([
      "内置",
      "项目",
      "用户",
    ]);
  });

  it("详情按需拉正文，收起再展开不重复请求", async () => {
    const calls = stubFetch((url) =>
      url === "/api/skills"
        ? json({ skills: [REVIEW] })
        : json({ skill: REVIEW, body: "# 正文\n\n步骤" }),
    );

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));
    await waitFor(() => expect(screen.getAllByTestId("skill-row")).toHaveLength(1));

    fireEvent.click(screen.getByTestId("skill-detail-toggle"));

    await waitFor(() => expect(screen.getByTestId("skill-body")).toHaveTextContent("步骤"));
    expect(calls.filter((call) => call.method === "GET").map((call) => call.url)).toEqual([
      "/api/skills",
      "/api/skills/review",
    ]);

    fireEvent.click(screen.getByTestId("skill-detail-toggle"));
    expect(screen.queryByTestId("skill-body")).toBeNull();

    fireEvent.click(screen.getByTestId("skill-detail-toggle"));
    await waitFor(() => expect(screen.getByTestId("skill-body")).toHaveTextContent("步骤"));
    // 正文只拉一次：收起再展开用缓存。
    expect(calls.filter((call) => call.method === "GET")).toHaveLength(2);
  });

  it("说明是一句话，且不含内部路径与优先级细节", async () => {
    stubFetch(() => json({ skills: [] }));

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));

    const desc = screen.getByTestId("skills-desc").textContent ?? "";
    expect(desc).not.toContain("/");
    expect(desc).not.toContain("~");
    expect(desc.split("。").filter((part) => part.trim() !== "")).toHaveLength(1);
    expect(desc.length).toBeLessThanOrEqual(60);
    // 钉语义要点：换一句 40 字但不同义的文案不能通过。
    expect(desc).toContain("自动安装到所选层级");
    expect(desc).toContain("手动");
    expect(desc).toContain("重新扫描");
  });

  it("导入默认用户级：发一次带层级头的 POST，成功后重拉列表", async () => {
    const imported = {
      name: "imported",
      description: "新导入",
      source: "/home/.mini-harness/skills/imported/SKILL.md",
      layer: "user",
      enabled: true,
    };
    let listed = [REVIEW];
    const calls = stubFetch((_url, init) => {
      if (init.method === "POST") {
        listed = [imported, REVIEW];
        return json({ skill: imported }, 201);
      }
      return json({ skills: listed });
    });

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));
    await waitFor(() => expect(screen.getAllByTestId("skill-row")).toHaveLength(1));
    expect((screen.getByTestId("skill-import-layer") as HTMLSelectElement).value).toBe("user");

    const file = new File(["PK"], "demo.zip", { type: "application/zip" });
    fireEvent.change(screen.getByTestId("skill-import-file"), { target: { files: [file] } });

    await waitFor(() => expect(calls).toHaveLength(3));
    expect(calls[1]).toMatchObject({
      url: "/api/skills/import",
      method: "POST",
      body: file,
    });
    expect(calls[1].headers["x-skill-layer"]).toBe("user");
    expect(calls[1].headers["x-skill-overwrite"]).toBe("false");
    // 成功后按宿主真源重拉，不在本地追加。
    expect(calls[2]).toMatchObject({ url: "/api/skills", method: "GET" });
    await waitFor(() => expect(screen.getByTestId("skill-import-notice")).toHaveTextContent("用户级"));
    expect(screen.getAllByTestId("skill-name").map((node) => node.textContent)).toEqual([
      "imported",
      "review",
    ]);
  });

  it("同名冲突弹确认框；取消后不重拉、不新增行", async () => {
    const calls = stubFetch((_url, init) => {
      if (init.method === "POST") {
        return json(
          {
            error: {
              code: "SKILL_EXISTS",
              detail: "「review」已存在于项目级；覆盖会替换那一份，取消则保持原样。",
            },
          },
          409,
        );
      }
      return json({ skills: [REVIEW] });
    });

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));
    await waitFor(() => expect(screen.getAllByTestId("skill-row")).toHaveLength(1));

    const file = new File(["PK"], "review.zip", { type: "application/zip" });
    fireEvent.change(screen.getByTestId("skill-import-file"), { target: { files: [file] } });

    await waitFor(() => expect(screen.getByTestId("skill-conflict")).toBeInTheDocument());
    expect(screen.getByTestId("skill-conflict-detail")).toHaveTextContent("项目级");

    fireEvent.click(screen.getByTestId("skill-conflict-cancel"));

    expect(screen.queryByTestId("skill-conflict")).toBeNull();
    expect(screen.getAllByTestId("skill-row")).toHaveLength(1);
    expect(calls.filter((call) => call.method === "GET")).toHaveLength(1);
    expect(calls.filter((call) => call.method === "POST")).toHaveLength(1);
  });

  it("覆盖会带 overwrite 头重发，成功后重拉", async () => {
    const imported = {
      name: "review",
      description: "新版",
      source: "/home/.mini-harness/skills/review/SKILL.md",
      layer: "user",
      enabled: true,
    };
    let attempts = 0;
    const calls = stubFetch((_url, init) => {
      if (init.method === "POST") {
        attempts += 1;
        if (attempts === 1) {
          return json(
            {
              error: {
                code: "SKILL_EXISTS",
                detail: "「review」已存在于项目级；覆盖会替换那一份，取消则保持原样。",
              },
            },
            409,
          );
        }
        return json({ skill: imported }, 201);
      }
      return json({ skills: attempts === 0 ? [REVIEW] : [imported] });
    });

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));
    await waitFor(() => expect(screen.getAllByTestId("skill-row")).toHaveLength(1));

    const file = new File(["PK"], "review.zip", { type: "application/zip" });
    fireEvent.change(screen.getByTestId("skill-import-file"), { target: { files: [file] } });
    await waitFor(() => expect(screen.getByTestId("skill-conflict")).toBeInTheDocument());

    fireEvent.click(screen.getByTestId("skill-conflict-ok"));

    await waitFor(() => expect(calls.filter((call) => call.method === "POST")).toHaveLength(2));
    expect(calls[2]).toMatchObject({ url: "/api/skills/import", method: "POST", body: file });
    expect(calls[2].headers["x-skill-overwrite"]).toBe("true");
    await waitFor(() => expect(screen.getByTestId("skill-import-notice")).toHaveTextContent("用户级"));
  });

  it("导入失败只显示宿主 detail，不拼内部码", async () => {
    stubFetch((_url, init) => {
      if (init.method === "POST") {
        return json(
          {
            error: {
              code: "INVALID_ARGUMENT",
              detail: "技能包里缺少 SKILL.md；请把 SKILL.md 放在技能目录的第一层后重新打包。",
            },
          },
          400,
        );
      }
      return json({ skills: [REVIEW] });
    });

    render(<SettingsPanel />);
    fireEvent.click(screen.getByTestId("settings-tab-skills"));
    await waitFor(() => expect(screen.getAllByTestId("skill-row")).toHaveLength(1));

    const file = new File(["nope"], "broken.zip", { type: "application/zip" });
    fireEvent.change(screen.getByTestId("skill-import-file"), { target: { files: [file] } });

    const notice = await screen.findByTestId("skill-import-error");
    expect(notice).toHaveTextContent("SKILL.md");
    expect(notice.textContent).not.toContain("INVALID_ARGUMENT");
    expect(notice.textContent).not.toContain("SKILL_");
  });
});
