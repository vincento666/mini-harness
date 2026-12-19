import { mkdirSync, writeFileSync } from "node:fs";
import type { Locator, Page } from "@playwright/test";

/**
 * 证据落盘默认关闭：只有显式 `E2E_EVIDENCE=1` 才写截图与 JSON。
 * 各 change 的证据 spec 都指向 `docs/verification/<change>/`：默认写盘会在跑别的
 * change 的用例时覆盖它们的目录，所以出证据必须由人显式打开。
 */
export const EVIDENCE = process.env.E2E_EVIDENCE === "1";

export function ensureDir(dir: string): void {
  if (!EVIDENCE) return;
  mkdirSync(dir, { recursive: true });
}

export async function shot(page: Page, dir: string, file: string): Promise<void> {
  if (!EVIDENCE) return;
  mkdirSync(dir, { recursive: true });
  await page.screenshot({ path: `${dir}/${file}` });
}

export async function shotOf(locator: Locator, dir: string, file: string): Promise<void> {
  if (!EVIDENCE) return;
  mkdirSync(dir, { recursive: true });
  await locator.screenshot({ path: `${dir}/${file}` });
}

export function saveJson(dir: string, file: string, value: unknown): void {
  if (!EVIDENCE) return;
  mkdirSync(dir, { recursive: true });
  writeFileSync(`${dir}/${file}`, `${JSON.stringify(value, null, 2)}\n`);
}
