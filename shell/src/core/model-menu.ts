/** 模型选择菜单：设置里的档案与宿主侧 provider 都是候选；内置 provider 不作为候选（web-shell §6.1）。 */
export interface ModelMenuProfile {
  name: string;
  provider: string;
  model: string;
  base_url: string;
  api_key_env: string;
  window?: number;
  reserve?: number;
  /** 该档案选中的思考强度；缺省按模型默认档。 */
  reasoning_effort?: string;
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
  /** 记录里选中的思考强度；空串/缺省是「按模型默认档」。 */
  reasoning_effort?: string;
}

/** 一组强度档位（`GET /models/efforts`）：`levels` 为空表示这个模型没有开关。 */
export interface EffortLevels {
  levels: string[];
  default: string | null;
}

/** 强度目录：provider 级兜底 + 模型级实测覆盖。 */
export interface ModelEffortCatalog {
  providers: Record<string, EffortLevels>;
  models: Array<{ provider: string; model: string } & EffortLevels>;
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
  if (profile.reasoning_effort !== undefined && profile.reasoning_effort !== "") {
    body.reasoning_effort = profile.reasoning_effort;
  }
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
    // 记录里选过强度就带上：菜单切换沿用同一档，没选过则不传（按模型默认档）。
    const effort = provider.reasoning_effort ?? "";
    if (effort !== "") body.reasoning_effort = effort;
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

/** 强度的显示名：与 DSH 菜单一致用英文档位名（标签仍是中文「推理等级」）。 */
export const EFFORT_LABELS: Record<string, string> = {
  off: "Off",
  low: "Low",
  high: "High",
  max: "Max",
};

export function effortLabel(level: string | null): string {
  if (level === null || level === "") return "不支持";
  return EFFORT_LABELS[level] ?? level;
}

/** 强度候选：模型级实测覆盖 → provider 级兜底 → 空（这个模型没有强度开关）。 */
export function effortLevelsFor(
  catalog: ModelEffortCatalog | null,
  provider: string,
  model: string | null,
): { levels: string[]; default: string | null } {
  if (catalog !== null) {
    const exact = catalog.models.find(
      (item) => item.provider === provider && item.model === (model ?? ""),
    );
    if (exact !== undefined) return { levels: exact.levels, default: exact.default };
    const fallback = catalog.providers[provider];
    if (fallback !== undefined) return { levels: fallback.levels, default: fallback.default };
  }
  // 目录还没回来（或旧宿主没有这个端点）：先按内核同一份词表兜底，选完由宿主说了算。
  return { levels: ["off", "low", "high", "max"], default: "high" };
}
