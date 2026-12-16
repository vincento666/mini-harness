// 复核临时配置：只把浏览器换成系统 Chrome（沙箱装不上 playwright 自带 chromium）。
// 其余沿用 playwright.start.config.ts 原文，不动仓库里的配置。
import base from "./playwright.start.config";

const projects = (base.projects ?? []).map((project) => ({
  ...project,
  use: { ...project.use, channel: "chrome" },
}));

export default { ...base, projects };
