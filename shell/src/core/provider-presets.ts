/**
 * 启动引导与设置共用的 provider 预设；值与宿主 `PRESET_KEYS` 同源。
 * 这里只存环境变量名，MUST NOT 出现密钥值。
 * 只列宿主 `preset` 模式接受的三个预设：自定义端点走 `ProviderForm` 的 `custom` 模式，
 * 不在这张表里（列进来会提交出宿主拒收的 `preset=custom`）。
 */

export interface ProviderPreset {
  key: string;
  label: string;
  provider: string;
  base_url: string;
  model: string;
  api_key_env: string;
}

export const PROVIDER_PRESETS: readonly ProviderPreset[] = [
  {
    key: "deepseek",
    label: "DeepSeek",
    provider: "deepseek",
    base_url: "https://api.deepseek.com",
    model: "deepseek-chat",
    api_key_env: "DEEPSEEK_API_KEY",
  },
  {
    key: "openrouter",
    label: "OpenRouter",
    provider: "openrouter",
    base_url: "https://openrouter.ai/api/v1",
    model: "qwen/qwen4-35b-a3b",
    api_key_env: "OPENROUTER_API_KEY",
  },
  {
    key: "openai",
    label: "OpenAI",
    provider: "openai",
    base_url: "https://api.openai.com/v1",
    model: "",
    api_key_env: "MINIHNS_API_KEY",
  },
];

export function presetByKey(key: string): ProviderPreset {
  return PROVIDER_PRESETS.find((item) => item.key === key) ?? PROVIDER_PRESETS[0]!;
}

/**
 * 预设的视觉默认：按各预设当前默认模型是否支持图片输入给值，用户可改。
 * deepseek-chat 不吃图片；OpenAI 与 OpenRouter 的默认模型按视觉处理。
 */
const PRESET_VISION: Record<string, boolean> = {
  deepseek: false,
  openai: true,
  openrouter: true,
};

export function presetVision(key: string): boolean {
  return PRESET_VISION[key] ?? false;
}

/** 视觉开关的唯一读法：宿主字段 > 壳侧保存的勾选 > 预设默认（自定义端点默认关）。 */
export function providerVision(
  provider: { id: string; mode: string; preset: string; vision?: boolean },
  saved: Record<string, boolean> | undefined,
): boolean {
  if (typeof provider.vision === "boolean") return provider.vision;
  const local = saved?.[provider.id];
  if (typeof local === "boolean") return local;
  return provider.mode === "preset" ? presetVision(provider.preset) : false;
}

/** 有任一档案填了 provider 就视为已配置，启动引导不再出现。 */
export function isProviderConfigured(profiles: readonly { provider: string }[]): boolean {
  return profiles.some((profile) => profile.provider.trim() !== "");
}
