/**
 * 启动引导与设置共用的 provider 预设；值与宿主 `PROVIDER_PRESETS` 同源。
 * 这里只存环境变量名，MUST NOT 出现密钥值。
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
  {
    key: "custom",
    label: "自定义（OpenAI 兼容）",
    provider: "openai",
    base_url: "",
    model: "",
    api_key_env: "",
  },
];

export function presetByKey(key: string): ProviderPreset {
  return PROVIDER_PRESETS.find((item) => item.key === key) ?? PROVIDER_PRESETS[0]!;
}

/** 有任一档案填了 provider 就视为已配置，启动引导不再出现。 */
export function isProviderConfigured(profiles: readonly { provider: string }[]): boolean {
  return profiles.some((profile) => profile.provider.trim() !== "");
}
