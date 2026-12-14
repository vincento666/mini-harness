/** 模型选择菜单的两组选项：设置里的档案在前，内置 provider 在后（design §7.2）。 */
export interface ModelMenuProfile {
  name: string;
  provider: string;
  model: string;
  base_url: string;
  api_key_env: string;
  window?: number;
  reserve?: number;
}

export interface ModelOption {
  key: string;
  label: string;
  detail: string;
  body: Record<string, unknown>;
}

/** 内置端点的词表与 Python 侧的 `PROVIDER_NAMES` 同源；这里只决定菜单里列哪几个。 */
export const BUILTIN_PROVIDERS = ["mock", "openai", "deepseek", "openrouter"] as const;

function profileBody(profile: ModelMenuProfile): Record<string, unknown> {
  // mock 的选择不接受端点三项：给 null 会 400，所以只发 provider。
  if (profile.provider === "mock") return { provider: "mock" };
  const body: Record<string, unknown> = { provider: profile.provider };
  if (profile.model !== "") body.model = profile.model;
  if (profile.base_url !== "") body.base_url = profile.base_url;
  if (profile.api_key_env !== "") body.api_key_env = profile.api_key_env;
  if (profile["window"] !== undefined) body["window"] = profile["window"];
  if (profile.reserve !== undefined) body.reserve = profile.reserve;
  return body;
}

export function modelOptions(profiles: readonly ModelMenuProfile[]): ModelOption[] {
  const saved = profiles.map((profile) => ({
    key: `profile:${profile.name}`,
    label: profile.name,
    detail: profile.model === "" ? profile.provider : `${profile.provider}/${profile.model}`,
    body: profileBody(profile),
  }));
  const builtins = BUILTIN_PROVIDERS.map((provider) => ({
    key: `provider:${provider}`,
    label: provider,
    detail: provider === "openai" ? "内置 · 需要 model" : "内置",
    body: { provider },
  }));
  return [...saved, ...builtins];
}
