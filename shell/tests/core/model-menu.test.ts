import { describe, expect, it } from "vitest";
import { providerOptions } from "../../src/core/model-menu";

describe("providerOptions", () => {
  it("视觉随选择一起带进 /model 请求体", () => {
    const options = providerOptions([
      {
        id: "p1",
        mode: "preset",
        preset: "openrouter",
        provider: "openrouter",
        base_url: "https://openrouter.ai/api/v1",
        model: "qwen/qwen4-35b-a3b",
        has_token: true,
        default: true,
        vision: true,
      },
    ]);

    expect(options[0]?.body).toMatchObject({
      provider: "openrouter",
      model: "qwen/qwen4-35b-a3b",
      base_url: "https://openrouter.ai/api/v1",
      vision: true,
    });
  });

  it("宿主没回 vision 时按预设默认，自定义端点默认关", () => {
    const [preset, custom] = providerOptions([
      {
        id: "p1",
        mode: "preset",
        preset: "deepseek",
        provider: "deepseek",
        base_url: "https://api.deepseek.com",
        model: "deepseek-chat",
        has_token: true,
        default: true,
      },
      {
        id: "p2",
        mode: "custom",
        preset: "",
        provider: "openai",
        base_url: "http://127.0.0.1:9/v1",
        model: "local",
        has_token: false,
        default: false,
      },
    ]);

    expect(preset?.body.vision).toBe(false);
    expect(custom?.body.vision).toBe(false);
  });

  it("记录里的 vision 优先于预设默认", () => {
    const [option] = providerOptions([
      {
        id: "p1",
        mode: "preset",
        preset: "openai",
        provider: "openai",
        base_url: "https://api.openai.com/v1",
        model: "gpt-4o-mini",
        has_token: true,
        default: true,
        vision: false,
      },
    ]);

    expect(option?.body.vision).toBe(false);
  });
});
