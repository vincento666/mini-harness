/** 模型选择菜单：设置里的档案与宿主侧 provider 都是候选；内置 provider 不作为候选（web-shell §6.1）。 */
export interface ModelMenuProfile {
  name: string;
  provider: string;
  model: string;
  base_url: string;
  api_key_env: string;
  window?: number;
  reserve?: number;
}

/** 宿主侧 provider（`GET /providers` 的公开视图）：token 只在宿主里，壳侧不持有。 */
export interface HostProvider {
  id: string;
  mode: "preset" | "custom";
  preset: string;
  provider: string;
  base_url: string;
  model: string;
  has_token: boolean;
  default: boolean;
}

export interface ModelOption {
  key: string;
  label: string;
  detail: string;
  /** 品牌图标认名：profile 的 provider 或宿主 preset。 */
  iconName: string;
  /** 宿主 preset key；自定义 provider 为空。 */
  iconPreset?: string;
  body: Record<string, unknown>;
}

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
  return profiles.map((profile) => ({
    key: `profile:${profile.name}`,
    label: profile.name,
    detail: profile.model === "" ? profile.provider : `${profile.provider}/${profile.model}`,
    iconName: profile.provider,
    body: profileBody(profile),
  }));
}

/**
 * 宿主侧 provider 的候选：设置里加过的服务要能在会话里直接切（UAT-B13）。
 *
 * 端点与模型照记录填，**不带 `api_key_env`**：token 只在宿主里，壳侧拿不到环境变量名；
 * 同 provider 的切换沿用会话当前的密钥槽。跨 provider 的密钥注入需要宿主在
 * `/sessions/{id}/model` 接 `provider_id`，那颗缺口由变更文档记着，不在壳侧伪造。
 */
export function providerOptions(providers: readonly HostProvider[]): ModelOption[] {
  return providers.map((provider) => {
    const body: Record<string, unknown> = { provider: provider.provider };
    if (provider.model !== "") body.model = provider.model;
    if (provider.base_url !== "") body.base_url = provider.base_url;
    return {
      key: `provider:${provider.id}`,
      label: provider.mode === "preset" ? provider.preset : provider.provider,
      detail: `${provider.provider}/${provider.model}`,
      iconName: provider.mode === "preset" ? provider.preset : provider.base_url || provider.provider,
      iconPreset: provider.mode === "preset" ? provider.preset : undefined,
      body,
    };
  });
}
