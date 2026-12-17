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
  /** 这个预设是否接受 `reasoning_effort`；具体模型仍可能忽略（粗粒度能力位）。 */
  supports_reasoning_effort: boolean;
}

export const PROVIDER_PRESETS: readonly ProviderPreset[] = [
  {
    key: "deepseek",
    label: "DeepSeek",
    provider: "deepseek",
    base_url: "https://api.deepseek.com",
    model: "deepseek-chat",
    api_key_env: "DEEPSEEK_API_KEY",
    // DeepSeek 官方 chat completions 没有 reasoning_effort：思考强度不可调。
    supports_reasoning_effort: false,
  },
  {
    key: "openrouter",
    label: "OpenRouter",
    provider: "openrouter",
    base_url: "https://openrouter.ai/api/v1",
    model: "qwen/qwen4-35b-a3b",
    api_key_env: "OPENROUTER_API_KEY",
    supports_reasoning_effort: true,
  },
  {
    key: "openai",
    label: "OpenAI",
    provider: "openai",
    base_url: "https://api.openai.com/v1",
    model: "",
    api_key_env: "MINIHNS_API_KEY",
    supports_reasoning_effort: true,
  },
];

export function presetByKey(key: string): ProviderPreset {
  return PROVIDER_PRESETS.find((item) => item.key === key) ?? PROVIDER_PRESETS[0]!;
}

/** 有任一档案填了 provider 就视为已配置，启动引导不再出现。 */
export function isProviderConfigured(profiles: readonly { provider: string }[]): boolean {
  return profiles.some((profile) => profile.provider.trim() !== "");
}
