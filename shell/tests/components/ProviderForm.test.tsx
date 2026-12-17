// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ProviderForm from "../../src/components/ProviderForm";
import { DEFAULT_SETTINGS } from "../../src/runtime/prefs";
import type { ProviderInput, ProviderModelsResponse, ProviderView } from "../../src/runtime/types";
import { useAppStore } from "../../src/stores/app";

const CUSTOM_VIEW: ProviderView = {
  id: "p-custom",
  mode: "custom",
  preset: "",
  provider: "openai",
  base_url: "https://127.0.0.1:8443/v1",
  model: "m1",
  proxy: "",
  has_token: true,
  default: true,
  allow_insecure_tls: false,
  ca_bundle: "",
  reasoning_effort: "",
};

function viewOf(input: ProviderInput): ProviderView {
  return {
    ...CUSTOM_VIEW,
    id: input.id ?? "p-new",
    mode: input.mode,
    preset: input.preset ?? "",
    base_url: input.base_url ?? CUSTOM_VIEW.base_url,
    model: input.model ?? "",
    proxy: input.proxy ?? "",
    allow_insecure_tls: input.allow_insecure_tls ?? false,
    ca_bundle: input.ca_bundle ?? "",
    reasoning_effort: input.reasoning_effort ?? "",
  };
}

function stubActions(listed: ProviderModelsResponse | null = null) {
  const saveProvider = vi.fn(async (input: ProviderInput) => viewOf(input));
  const fetchProviderModels = vi.fn(async () => listed);
  const useProvider = vi.fn(async () => CUSTOM_VIEW);
  useAppStore.setState({
    phase: "ready",
    providersError: null,
    saveProvider,
    fetchProviderModels,
    useProvider,
  });
  return { saveProvider, fetchProviderModels, useProvider };
}

function fillCustom(model = "m1") {
  fireEvent.click(screen.getByTestId("provider-mode-custom"));
  fireEvent.change(screen.getByTestId("provider-base-url"), {
    target: { value: "https://127.0.0.1:8443/v1" },
  });
  fireEvent.change(screen.getByTestId("provider-model"), { target: { value: model } });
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

describe("ProviderForm TLS", () => {
  it("自定义显示 TLS 开关与 CA 路径且默认关闭，预设不显示", () => {
    stubActions();
    render(<ProviderForm submitLabel="保存" onDone={() => {}} />);

    expect(screen.queryByTestId("provider-tls")).toBeNull();
    fireEvent.click(screen.getByTestId("provider-mode-custom"));
    expect(screen.getByTestId("provider-tls")).toBeInTheDocument();
    expect(screen.getByTestId("provider-allow-insecure-tls")).not.toBeChecked();
    expect(screen.getByTestId("provider-ca-bundle")).toHaveValue("");
    expect(screen.queryByTestId("provider-insecure-warning")).toBeNull();
  });

  it("打开跳过校验时出现明确警示", () => {
    stubActions();
    render(<ProviderForm submitLabel="保存" onDone={() => {}} />);
    fireEvent.click(screen.getByTestId("provider-mode-custom"));

    fireEvent.click(screen.getByTestId("provider-allow-insecure-tls"));

    expect(screen.getByTestId("provider-insecure-warning")).toHaveTextContent(
      "不校验证书，仅用于自签名/内网端点",
    );
  });

  it("自定义保存把 TLS 开关与 CA 路径交给宿主", async () => {
    const actions = stubActions();
    render(<ProviderForm submitLabel="保存" onDone={() => {}} />);
    fillCustom();
    fireEvent.click(screen.getByTestId("provider-allow-insecure-tls"));
    fireEvent.change(screen.getByTestId("provider-ca-bundle"), {
      target: { value: "/etc/ssl/private-ca.pem" },
    });
    fireEvent.click(screen.getByTestId("provider-model-mode-manual"));

    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() => expect(actions.saveProvider).toHaveBeenCalledTimes(1));
    expect(actions.saveProvider.mock.calls[0]![0]).toMatchObject({
      mode: "custom",
      base_url: "https://127.0.0.1:8443/v1",
      model: "m1",
      allow_insecure_tls: true,
      ca_bundle: "/etc/ssl/private-ca.pem",
    });
    expect(actions.fetchProviderModels).not.toHaveBeenCalled();
  });
});

describe("ProviderForm 模型名来源", () => {
  it("手动填写：保存不依赖 /models，保存后直接设为默认", async () => {
    const actions = stubActions();
    const onDone = vi.fn();
    render(<ProviderForm submitLabel="保存" onDone={onDone} />);
    fillCustom("local-model");
    fireEvent.click(screen.getByTestId("provider-model-mode-manual"));

    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(actions.saveProvider).toHaveBeenCalledWith(
      expect.objectContaining({ model: "local-model" }),
    );
    expect(actions.fetchProviderModels).not.toHaveBeenCalled();
    expect(actions.useProvider).toHaveBeenCalledWith("p-new");
  });

  it("自动获取成功：列出端点模型并选一个保存", async () => {
    const actions = stubActions({
      provider: { ...CUSTOM_VIEW, id: "p-new", model: "m2" },
      models: ["m1", "m2"],
      source: "remote",
      detail: null,
    });
    const onDone = vi.fn();
    render(<ProviderForm submitLabel="保存" onDone={onDone} />);
    fillCustom();

    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() => expect(screen.getByTestId("provider-model-select")).toBeInTheDocument());
    expect(screen.getByTestId("provider-models-source")).toHaveTextContent(
      "已从模型服务获取模型列表",
    );
    fireEvent.change(screen.getByTestId("provider-model-select"), { target: { value: "m1" } });
    fireEvent.click(screen.getByTestId("provider-model-use"));

    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(actions.useProvider).toHaveBeenCalledWith("p-new");
    const saved = actions.saveProvider.mock.calls.at(-1)![0];
    expect(saved.model).toBe("m1");
  });

  it("自动获取失败：切手动并保留已填模型名，仍可完成", async () => {
    stubActions({
      provider: { ...CUSTOM_VIEW, id: "p-new", model: "local-model" },
      models: ["local-model"],
      source: "static",
      detail: "模型列表拉取失败：HTTP 404",
    });
    const onDone = vi.fn();
    render(<ProviderForm submitLabel="保存" onDone={onDone} />);
    fillCustom("local-model");

    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() =>
      expect(screen.getByTestId("provider-models-source")).toHaveTextContent("自动获取失败"),
    );
    expect(screen.getByTestId("provider-model-input")).toHaveValue("local-model");
    expect(screen.queryByTestId("provider-model-select")).toBeNull();
    expect(screen.getByTestId("provider-models-detail")).toHaveTextContent("HTTP 404");

    fireEvent.click(screen.getByTestId("provider-model-use"));
    await waitFor(() => expect(onDone).toHaveBeenCalled());
  });

  it("自动与手动来回切换不丢已填值", () => {
    stubActions();
    render(<ProviderForm submitLabel="保存" onDone={() => {}} />);
    fillCustom("kept-model");

    fireEvent.click(screen.getByTestId("provider-model-mode-manual"));
    expect(screen.getByTestId("provider-model")).toHaveValue("kept-model");
    fireEvent.click(screen.getByTestId("provider-model-mode-auto"));
    expect(screen.getByTestId("provider-model")).toHaveValue("kept-model");
  });
});

describe("ProviderForm 思考强度", () => {
  it("自定义可选档位并随保存提交", async () => {
    const actions = stubActions();
    render(<ProviderForm submitLabel="保存" onDone={() => {}} />);
    fillCustom();
    fireEvent.click(screen.getByTestId("provider-model-mode-manual"));

    const select = screen.getByTestId("provider-reasoning-effort");
    expect(Array.from(select.querySelectorAll("option")).map((item) => item.value)).toEqual([
      "",
      "off",
      "low",
      "high",
      "max",
    ]);
    fireEvent.change(select, { target: { value: "low" } });
    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() => expect(actions.saveProvider).toHaveBeenCalled());
    expect(actions.saveProvider.mock.calls[0]![0]).toMatchObject({ reasoning_effort: "low" });
  });

  it("预设按服务商能力位显示或标不支持", () => {
    stubActions();
    render(<ProviderForm submitLabel="保存" onDone={() => {}} />);

    // 默认预设是 DeepSeek：没有 reasoning_effort，标「不支持」。
    expect(screen.getByTestId("provider-reasoning-unsupported")).toHaveTextContent(
      "当前服务不支持思考强度",
    );
    expect(screen.queryByTestId("provider-reasoning-effort")).toBeNull();

    fireEvent.change(screen.getByTestId("provider-preset"), { target: { value: "openai" } });
    expect(screen.getByTestId("provider-reasoning-effort")).toBeInTheDocument();
    expect(screen.queryByTestId("provider-reasoning-unsupported")).toBeNull();
  });
});
