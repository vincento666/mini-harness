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
    expect(screen.getByTestId("provider-preset-deepseek")).toHaveAttribute("aria-checked", "true");
    // 预设卡与表单头都用 DeepSeek 品牌 mark，不是系统主题图标。
    for (const host of ["provider-preset-deepseek", "provider-form-head"]) {
      const icon = screen.getByTestId(host).querySelector('[data-testid="provider-icon"]');
      expect(icon).toHaveAttribute("data-brand", "deepseek");
      expect(icon).toHaveAttribute("data-kind", "brand");
    }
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

    expect(screen.queryByTestId("provider-preset-cards")).toBeNull();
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

    const options = screen
      .getByTestId("provider-preset-cards")
      .querySelectorAll('[role="radio"]');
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
    fireEvent.click(screen.getByTestId("provider-preset-openrouter"));

    expect(screen.getByTestId("provider-token")).toHaveValue("");
    expect(screen.getByTestId("provider-endpoint")).toHaveTextContent("openrouter.ai");
  });

  it("视觉默认按预设的模型能力给，切预设跟着换、保存时随 provider 提交", async () => {
    const actions = stubProviderActions(null);
    render(<StartDialog onClose={() => {}} />);

    // DeepSeek 默认不吃图片；OpenAI / OpenRouter 按视觉处理。
    expect(screen.getByTestId("provider-vision")).not.toBeChecked();
    fireEvent.click(screen.getByTestId("provider-preset-openai"));
    expect(screen.getByTestId("provider-vision")).toBeChecked();

    // 默认值只是建议，人可以改回去。
    fireEvent.click(screen.getByTestId("provider-vision"));
    expect(screen.getByTestId("provider-vision")).not.toBeChecked();

    fireEvent.change(screen.getByTestId("provider-token"), { target: { value: "sk-abc" } });
    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() => expect(actions.saveProvider).toHaveBeenCalled());
    expect(actions.saveProvider.mock.calls[0]?.[0]).toMatchObject({
      preset: "openai",
      vision: false,
    });
  });

  it("自定义模式视觉默认关闭，勾选后随保存提交", async () => {
    const actions = stubProviderActions(null);
    render(<StartDialog onClose={() => {}} />);

    fireEvent.click(screen.getByTestId("provider-mode-custom"));
    expect(screen.getByTestId("provider-vision")).not.toBeChecked();

    fireEvent.change(screen.getByTestId("provider-base-url"), {
      target: { value: "http://127.0.0.1:8000/v1" },
    });
    fireEvent.change(screen.getByTestId("provider-model"), { target: { value: "local-vl" } });
    fireEvent.click(screen.getByTestId("provider-vision"));
    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() => expect(actions.saveProvider).toHaveBeenCalled());
    expect(actions.saveProvider.mock.calls[0]?.[0]).toMatchObject({
      mode: "custom",
      model: "local-vl",
      vision: true,
    });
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
      vision: false,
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
