import { chromium } from "@playwright/test";

const OUT = process.argv[2];
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
await page.addInitScript(([key, value]) => localStorage.setItem(key, value), [
  "minihns.web.token",
  "e2e-web-token-0123456789abcdef0123",
]);
await page.goto("http://127.0.0.1:19452/");
await page.waitForTimeout(2500);
const nodes = await page.evaluate(() =>
  Array.from(document.querySelectorAll("p"))
    .filter((node) => (node.textContent ?? "").includes("暂无会话"))
    .map((node) => {
      const style = getComputedStyle(node);
      return {
        text: node.textContent,
        classes: node.className,
        fontSize: style.fontSize,
        lineHeight: style.lineHeight,
        color: style.color,
        padding: `${style.paddingTop} ${style.paddingRight} ${style.paddingBottom} ${style.paddingLeft}`,
      };
    }),
);
console.log(JSON.stringify({ nodes }, null, 1));
await page.screenshot({ path: `${OUT}/r3-empty-state-dark.png` });
await browser.close();
