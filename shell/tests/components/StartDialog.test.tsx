// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import StartDialog from "../../src/components/StartDialog";
import { DEFAULT_SETTINGS } from "../../src/runtime/prefs";
import { useAppStore } from "../../src/stores/app";

afterEach(() => {
  cleanup();
  localStorage.clear();
  useAppStore.setState({ settings: structuredClone(DEFAULT_SETTINGS) });
});

describe("StartDialog", () => {
  it("首屏给预设与 model，高级折叠；没有 session id / 密钥值控件", () => {
    render(<StartDialog onClose={() => {}} />);

    expect(screen.getByTestId("start-dialog")).toBeInTheDocument();
    expect(screen.getByTestId("start-preset")).toHaveValue("deepseek");
    expect(screen.getByTestId("start-model")).toHaveValue("deepseek-chat");
    expect(screen.getByTestId("start-advanced")).not.toHaveAttribute("open");
    expect(screen.queryByLabelText(/session/i)).toBeNull();
    const inputs = Array.from(document.querySelectorAll("input"));
    expect(inputs.some((input) => input.type === "password")).toBe(false);
    expect(screen.getByTestId("start-api-key-env")).toHaveValue("DEEPSEEK_API_KEY");
  });

  it("切预设会重填端点三项", () => {
    render(<StartDialog onClose={() => {}} />);

    fireEvent.change(screen.getByTestId("start-preset"), { target: { value: "openrouter" } });

    expect(screen.getByTestId("start-model")).toHaveValue("qwen/qwen4-35b-a3b");
    expect(screen.getByTestId("start-base-url")).toHaveValue("https://openrouter.ai/api/v1");
    expect(screen.getByTestId("start-api-key-env")).toHaveValue("OPENROUTER_API_KEY");
  });

  it("提交保存为默认 provider/model，空字段回落预设", () => {
    const onClose = vi.fn();
    render(<StartDialog onClose={onClose} />);

    fireEvent.change(screen.getByTestId("start-preset"), { target: { value: "openrouter" } });
    fireEvent.change(screen.getByTestId("start-model"), { target: { value: "" } });
    fireEvent.click(screen.getByTestId("start-submit"));

    const settings = useAppStore.getState().settings;
    expect(settings.profiles).toHaveLength(1);
    expect(settings.profiles[0]).toMatchObject({
      name: "默认",
      provider: "openrouter",
      model: "qwen/qwen4-35b-a3b",
      base_url: "https://openrouter.ai/api/v1",
      api_key_env: "OPENROUTER_API_KEY",
      proxy: "",
    });
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(localStorage.getItem("shell:settings:1")).toContain('"provider":"openrouter"');
  });

  it("自定义预设缺端点三项时拒绝提交", () => {
    const onClose = vi.fn();
    render(<StartDialog onClose={onClose} />);

    fireEvent.change(screen.getByTestId("start-preset"), { target: { value: "custom" } });
    fireEvent.click(screen.getByTestId("start-submit"));

    expect(screen.getByTestId("start-error")).toHaveTextContent("model");
    expect(onClose).not.toHaveBeenCalled();
    expect(useAppStore.getState().settings.profiles).toHaveLength(0);
  });

  it("已有默认档案时原地更新首条并保留 window / reserve", () => {
    useAppStore.setState({
      settings: {
        ...structuredClone(DEFAULT_SETTINGS),
        profiles: [
          {
            name: "旧",
            provider: "deepseek",
            model: "old",
            base_url: "https://old",
            api_key_env: "OLD_KEY",
            proxy: "",
            window: 128000,
            reserve: 4096,
          },
          { name: "第二", provider: "openai", model: "x", base_url: "y", api_key_env: "Z", proxy: "" },
        ],
      },
    });
    render(<StartDialog onClose={() => {}} />);

    fireEvent.click(screen.getByTestId("start-submit"));

    const profiles = useAppStore.getState().settings.profiles;
    expect(profiles).toHaveLength(2);
    expect(profiles[0]).toMatchObject({ name: "旧", provider: "deepseek", window: 128000, reserve: 4096 });
    expect(profiles[1]?.name).toBe("第二");
  });
});
