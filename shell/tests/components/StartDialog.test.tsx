// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import StartDialog from "../../src/components/StartDialog";
import { DEFAULT_SETTINGS } from "../../src/runtime/prefs";
import type { ProviderInput, ProviderModelsResponse, ProviderView } from "../../src/runtime/types";
import { useAppStore } from "../../src/stores/app";

const VIEW: ProviderView = {
  id: "p-1",
  mode: "preset",
  preset: "deepseek",
  provider: "deepseek",
  base_url: "https://api.deepseek.com",
  model: "deepseek-chat",
  proxy: "",
  has_token: true,
  default: true,
};

function stubProviderActions(listed: ProviderModelsResponse | null) {
  const saveProvider = vi.fn(async (_input: ProviderInput) => VIEW);
  const fetchProviderModels = vi.fn(async () => listed);
  const useProvider = vi.fn(async () => VIEW);
  useAppStore.setState({
    phase: "ready",
    providersError: null,
    saveProvider,
    fetchProviderModels,
    useProvider,
  });
  return { saveProvider, fetchProviderModels, useProvider };
}

afterEach(() => {
  cleanup();
  localStorage.clear();
  useAppStore.setState({
    settings: structuredClone(DEFAULT_SETTINGS),
    phase: "checking",
    providersError: null,
  });
});

describe("StartDialog", () => {
  it("预设模式只收 token：没有 model / base_url / 环境变量名输入", () => {
    stubProviderActions(null);
    render(<StartDialog onClose={() => {}} />);

    expect(screen.getByTestId("start-dialog")).toBeInTheDocument();
    expect(screen.getByTestId("provider-preset")).toHaveValue("deepseek");
    expect(screen.getByTestId("provider-token")).toHaveAttribute("type", "password");
    expect(screen.getByTestId("provider-endpoint")).toHaveTextContent("https://api.deepseek.com");
    expect(screen.queryByTestId("provider-model")).toBeNull();
    expect(screen.queryByTestId("provider-base-url")).toBeNull();
    expect(screen.queryByTestId("provider-advanced")).toBeNull();
    expect(screen.queryByLabelText(/session/i)).toBeNull();
  });

  it("高级用 chevron：aria-expanded 切换，展开后只有代理地址", () => {
    stubProviderActions(null);
    render(<StartDialog onClose={() => {}} />);

    const toggle = screen.getByTestId("provider-advanced-toggle");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(toggle.querySelector("svg")).not.toBeNull();

    fireEvent.click(toggle);

    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByTestId("provider-advanced")).toBeInTheDocument();
    expect(screen.getByTestId("provider-proxy")).toBeInTheDocument();
    expect(screen.getByTestId("provider-advanced")).toHaveTextContent("代理地址");
    expect(screen.getByTestId("provider-advanced")).not.toHaveTextContent("写死");
  });

  it("自定义与预设互斥：切过去清空另一侧，切回不残留", () => {
    stubProviderActions(null);
    render(<StartDialog onClose={() => {}} />);

    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: "sk-typed" } });
    fireEvent.click(screen.getByTestId("provider-mode-custom"));

    expect(screen.queryByTestId("provider-preset")).toBeNull();
    expect(screen.getByTestId("provider-base-url")).toHaveValue("");
    expect(screen.getByTestId("provider-model")).toHaveValue("");
    expect(screen.getByTestId("provider-token")).toHaveValue("");

    fireEvent.click(screen.getByTestId("provider-mode-preset"));
    expect(screen.getByTestId("provider-token")).toHaveValue("");
  });

  it("预设缺 API Key 时拒绝提交，不发请求", () => {
    const actions = stubProviderActions(null);
    render(<StartDialog onClose={() => {}} />);

    fireEvent.click(screen.getByTestId("provider-submit"));

    expect(screen.getByTestId("provider-error")).toHaveTextContent("请填写 API Key");
    expect(actions.saveProvider).not.toHaveBeenCalled();
  });

  it("自定义缺服务地址 / 模型名时拒绝提交", () => {
    const actions = stubProviderActions(null);
    render(<StartDialog onClose={() => {}} />);

    fireEvent.click(screen.getByTestId("provider-mode-custom"));
    fireEvent.click(screen.getByTestId("provider-submit"));

    expect(screen.getByTestId("provider-error")).toHaveTextContent("请填写服务地址与模型名");
    expect(actions.saveProvider).not.toHaveBeenCalled();
  });

  it("预设下拉只列宿主接受的三个预设，自定义走模式切换", () => {
    stubProviderActions(null);
    render(<StartDialog onClose={() => {}} />);

    const options = screen.getByTestId("provider-preset").querySelectorAll("option");
    expect(Array.from(options).map((option) => option.textContent)).toEqual([
      "DeepSeek",
      "OpenRouter",
      "OpenAI",
    ]);
  });

  it("切换预设清空已填 token（端点换了，旧 token 不能留下）", () => {
    stubProviderActions(null);
    render(<StartDialog onClose={() => {}} />);

    fireEvent.change(screen.getByTestId("provider-token"), {
      target: { value: "sk-draft-typed" },
    });
    fireEvent.change(screen.getByTestId("provider-preset"), {
      target: { value: "openrouter" },
    });

    expect(screen.getByTestId("provider-token")).toHaveValue("");
    expect(screen.getByTestId("provider-endpoint")).toHaveTextContent("openrouter.ai");
  });

  it("保存失败显示宿主给的可读原因，不只写「保存失败」", async () => {
    useAppStore.setState({
      phase: "ready",
      providersError: null,
      saveProvider: vi.fn(async () => {
        useAppStore.setState({
          providersError: "INVALID_ARGUMENT: preset 只接受 deepseek / openai / openrouter",
        });
        return null;
      }),
    });
    render(<StartDialog onClose={() => {}} />);

    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: "sk-abc" } });
    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() =>
      expect(screen.getByTestId("provider-error")).toHaveTextContent("preset 只接受"),
    );
    expect(screen.getByTestId("provider-error")).not.toHaveTextContent("INVALID_ARGUMENT");
    expect(screen.getByTestId("provider-error")).not.toHaveTextContent("保存失败");
  });

  it("提交后由宿主拉模型列表，选中后设为默认并关闭", async () => {
    const actions = stubProviderActions({
      provider: { ...VIEW, model: "m1" },
      models: ["m1", "m2"],
      source: "remote",
      detail: null,
    });
    const onClose = vi.fn();
    render(<StartDialog onClose={onClose} />);

    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: "sk-abc" } });
    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() => expect(screen.getByTestId("provider-model-select")).toBeInTheDocument());
    expect(actions.saveProvider).toHaveBeenCalledWith({
      id: undefined,
      mode: "preset",
      preset: "deepseek",
      model: undefined,
      token: "sk-abc",
      proxy: undefined,
    });
    expect(actions.fetchProviderModels).toHaveBeenCalledWith("p-1");
    expect(screen.getByTestId("provider-models-source")).toHaveTextContent(
      "已从模型服务获取模型列表",
    );

    fireEvent.change(screen.getByTestId("provider-model-select"), { target: { value: "m2" } });
    fireEvent.click(screen.getByTestId("provider-model-use"));

    await waitFor(() => expect(onClose).toHaveBeenCalled());
    expect(actions.useProvider).toHaveBeenCalledWith("p-1");
    // token 不落 localStorage，也不出现在正文里。
    expect(document.body.innerHTML).not.toContain("sk-abc");
    expect(localStorage.getItem("shell:settings:1") ?? "").not.toContain("sk-abc");
  });

  it("保存成功后立即清空输入：第二次保存不带 token，浏览器存储与正文无值", async () => {
    const actions = stubProviderActions({
      provider: { ...VIEW, model: "m1" },
      models: ["m1", "m2"],
      source: "remote",
      detail: null,
    });
    render(<StartDialog onClose={() => {}} />);
    const secret = "sk-clear-after-save";

    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: secret } });
    fireEvent.click(screen.getByTestId("provider-submit"));
    await waitFor(() => expect(screen.getByTestId("provider-model-select")).toBeInTheDocument());

    // 第一次保存把密钥交给宿主；输入框已随模型步骤消失，组件也不再持有它。
    expect(actions.saveProvider.mock.calls[0]![0].token).toBe(secret);
    expect(screen.queryByTestId("provider-token")).toBeNull();

    fireEvent.change(screen.getByTestId("provider-model-select"), { target: { value: "m2" } });
    fireEvent.click(screen.getByTestId("provider-model-use"));
    await waitFor(() => expect(actions.useProvider).toHaveBeenCalled());

    expect(actions.saveProvider.mock.calls[1]![0].token).toBeUndefined();
    expect(localStorage.getItem("shell:settings:1") ?? "").not.toContain(secret);
    expect(sessionStorage.getItem("shell:settings:1") ?? "").not.toContain(secret);
    expect(document.body.innerHTML).not.toContain(secret);
    const values = Array.from(document.querySelectorAll("input")).map(
      (node) => (node as HTMLInputElement).value,
    );
    expect(values).not.toContain(secret);
  });

  it("保存失败保留输入，且回显 detail 里的密钥被遮蔽", async () => {
    const secret = "sk-must-not-render";
    useAppStore.setState({
      phase: "ready",
      providersError: null,
      saveProvider: vi.fn(async () => {
        useAppStore.setState({
          providersError: `CREDENTIALS_WRITE_FAILED: 写入 ${secret} 失败`,
        });
        return null;
      }),
    });
    render(<StartDialog onClose={() => {}} />);

    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: secret } });
    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() => expect(screen.getByTestId("provider-error")).toHaveTextContent("写入"));
    expect(screen.getByTestId("provider-token")).toHaveValue(secret);
    expect(screen.getByTestId("provider-error")).not.toHaveTextContent(secret);
    expect(screen.getByTestId("provider-error")).toHaveTextContent("***");
  });

  it("选模型阶段第二次保存失败，也遮蔽本次输入过的 key", async () => {
    const secret = "sk-second-save";
    let saves = 0;
    useAppStore.setState({
      phase: "ready",
      providersError: null,
      saveProvider: vi.fn(async (_input: ProviderInput) => {
        saves += 1;
        if (saves === 1) return VIEW;
        useAppStore.setState({
          providersError: `CREDENTIALS_WRITE_FAILED: 模型保存 ${secret} 失败`,
        });
        return null;
      }),
      fetchProviderModels: vi.fn(async () => ({
        provider: { ...VIEW, model: "m1" },
        models: ["m1"],
        source: "remote" as const,
        detail: null,
      })),
      useProvider: vi.fn(async () => VIEW),
    });
    render(<StartDialog onClose={() => {}} />);

    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: secret } });
    fireEvent.click(screen.getByTestId("provider-submit"));
    await waitFor(() => expect(screen.getByTestId("provider-model-use")).toBeInTheDocument());

    fireEvent.click(screen.getByTestId("provider-model-use"));
    await waitFor(() =>
      expect(screen.getByTestId("provider-error")).toHaveTextContent("模型保存"),
    );
    expect(screen.getByTestId("provider-error")).not.toHaveTextContent(secret);
    expect(screen.getByTestId("provider-error")).toHaveTextContent("***");
    expect(localStorage.getItem("shell:settings:1") ?? "").not.toContain(secret);
  });

  it("模型列表 detail 回显本次 key 时渲染为 ***", async () => {
    const secret = "sk-models-detail";
    stubProviderActions({
      provider: { ...VIEW, model: "m1" },
      models: ["m1"],
      source: "remote",
      detail: `模型列表失败 ${secret}`,
    });
    render(<StartDialog onClose={() => {}} />);
    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: secret } });
    fireEvent.click(screen.getByTestId("provider-submit"));
    await waitFor(() => expect(screen.getByTestId("provider-models-detail")).toBeInTheDocument());
    expect(screen.getByTestId("provider-models-detail")).toHaveTextContent("***");
    expect(screen.getByTestId("provider-models-detail")).not.toHaveTextContent(secret);
  });

  it("设为默认失败时错误行遮蔽本次 key", async () => {
    const secret = "sk-default-fail";
    stubProviderActions({
      provider: { ...VIEW, model: "m1" },
      models: ["m1"],
      source: "remote",
      detail: null,
    });
    useAppStore.setState({
      useProvider: vi.fn(async () => {
        useAppStore.setState({ providersError: `CREDENTIALS_WRITE_FAILED: 默认 ${secret} 失败` });
        return null;
      }),
    });
    render(<StartDialog onClose={() => {}} />);
    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: secret } });
    fireEvent.click(screen.getByTestId("provider-submit"));
    await waitFor(() => expect(screen.getByTestId("provider-model-use")).toBeInTheDocument());
    fireEvent.click(screen.getByTestId("provider-model-use"));
    await waitFor(() => expect(screen.getByTestId("provider-error")).toHaveTextContent("默认"));
    expect(screen.getByTestId("provider-error")).toHaveTextContent("***");
    expect(screen.getByTestId("provider-error")).not.toHaveTextContent(secret);
  });

  it("首开宿主令牌失败时错误行遮蔽宿主令牌", async () => {
    const hostSecret = "host-token-secret";
    useAppStore.setState({
      phase: "no-token",
      providersError: null,
      submitToken: vi.fn(async () => {
        useAppStore.setState({ phase: "ready" });
      }),
      saveProvider: vi.fn(async (_input: ProviderInput) => {
        useAppStore.setState({ providersError: `CREDENTIALS_UNAVAILABLE: 令牌 ${hostSecret} 被拒` });
        return null;
      }),
    });
    render(<StartDialog onClose={() => {}} />);
    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: "sk-any" } });
    fireEvent.change(screen.getByTestId("provider-host-token"), { target: { value: hostSecret } });
    fireEvent.click(screen.getByTestId("provider-submit"));
    await waitFor(() => expect(screen.getByTestId("provider-error")).toHaveTextContent("被拒"));
    expect(screen.getByTestId("provider-error")).toHaveTextContent("***");
    expect(screen.getByTestId("provider-error")).not.toHaveTextContent(hostSecret);
  });

  it("拉取失败时列出常用模型并提示，不阻断保存", async () => {
    stubProviderActions({
      provider: { ...VIEW, model: "deepseek-chat" },
      models: ["deepseek-chat", "deepseek-reasoner"],
      source: "static",
      detail: "模型列表拉取失败：HTTP 401，已回落静态列表",
    });
    render(<StartDialog onClose={() => {}} />);

    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: "sk-abc" } });
    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() =>
      expect(screen.getByTestId("provider-models-source")).toHaveTextContent("常用模型"),
    );
    expect(screen.getByTestId("provider-models-detail")).toHaveTextContent("HTTP 401");
    expect(screen.getByTestId("provider-model-select")).toBeInTheDocument();
  });
});
