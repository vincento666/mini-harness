/** 模型选择菜单：只有设置里的档案是候选；内置 provider 不作为候选（web-shell §6.1）。 */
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
    body: profileBody(profile),
  }));
}
