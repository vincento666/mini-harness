import { mkdirSync } from "node:fs";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const FIXTURE = "e2e/fixtures/turns.json";
const OUT = "../docs/verification/image-attachment-alignment-shell";

const active = new Set<string>();

/** 1×1 透明 PNG：够走完 createImageBitmap → canvas → WebP。 */
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
  "base64",
);

async function seed(api: APIRequestContext, name: string): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    data: { provider: "mock", fixture: FIXTURE, workspace: `${process.cwd()}/.e2e/${name}` },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

/** 宿主 provider 面：会话是 mock，这里给同一个 provider 名字承载视觉开关。 */
async function mockProviders(page: Page, vision: boolean): Promise<void> {
  await page.route("**/api/providers", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        providers: [
          {
            id: "p-mock",
            mode: "custom",
            preset: "",
            provider: "mock",
            base_url: "",
            model: "mock",
            proxy: "",
            has_token: false,
            default: true,
            vision,
          },
        ],
        default_provider_id: "p-mock",
      }),
    }),
  );
}

async function open(page: Page, api: APIRequestContext, name: string): Promise<string> {
  const sessionId = await seed(api, name);
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("composer-input")).toBeEnabled();
  return sessionId;
}

function attach(page: Page, name: string, mimeType: string, content: Buffer | string) {
  const buffer = typeof content === "string" ? Buffer.from(content) : content;
  return page.getByTestId("composer-file-input").setInputFiles({ name, mimeType, buffer });
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request
      .delete(`/api/sessions/${sessionId}`, {
        headers: { Authorization: `Bearer ${WEB_TOKEN}` },
      })
      .catch(() => undefined);
    active.delete(sessionId);
  }
});

test("文本附件上传后随消息带 id，tag 显示文件名与大小", async ({ page, request }) => {
  await mockProviders(page, true);
  const sessionId = await open(page, request, "ws-attach-ok");
  await page.route("**/api/sessions/*/attachments", (route) =>
    route.fulfill({
      status: 201,
      contentType: "application/json",
      body: JSON.stringify({
        id: "att-1",
        name: "notes.txt",
        mime: "text/plain; charset=utf-8",
        bytes: 6,
      }),
    }),
  );
  // 上传是桩，宿主并不认识 att-1：这一条判的是壳侧的头与请求体，消息受理也一起桩掉。
  await page.route("**/api/sessions/*/messages", (route) =>
    route.fulfill({
      status: 202,
      contentType: "application/json",
      body: JSON.stringify({ turn_id: "t1", cursor: 1, queued: false }),
    }),
  );
  const messages: unknown[] = [];
  const uploads: { headers: Record<string, string>; finite: boolean }[] = [];
  page.on("request", (sent) => {
    if (sent.method() === "POST" && sent.url().includes("/attachments")) {
      uploads.push({ headers: sent.headers(), finite: sent.postDataBuffer() !== null });
    }
    if (sent.method() === "POST" && sent.url().includes("/messages")) {
      messages.push(sent.postDataJSON());
    }
  });

  await attach(page, "设计稿.txt", "text/plain; charset=utf-8", "hello\n");
  const tag = page.getByTestId("composer-attachment");
  await expect(tag).toContainText("设计稿.txt");
  await expect(tag).toContainText("TXT · 6 B");

  const input = page.getByTestId("composer-input");
  await input.fill(`看下附件 ${sessionId.slice(0, 4)}`);
  await input.press("Enter");

  await expect
    .poll(() => messages.length, { timeout: 10_000 })
    .toBeGreaterThan(0);
  expect(messages[0]).toMatchObject({ attachments: ["att-1"] });
  // 裸字节上传：带 ASCII 安全名头，body 不是 multipart。
  expect(uploads).toHaveLength(1);
  expect(uploads[0]!.headers["x-attachment-name"]).toBe("attachment.txt");
  expect(uploads[0]!.headers["content-type"] ?? "").not.toContain("multipart");
  expect(uploads[0]!.finite).toBe(true);
  await expect(tag).toHaveCount(0);
});

test("纯附件消息：content 为空也发得出去", async ({ page, request }) => {
  await mockProviders(page, true);
  await open(page, request, "ws-attach-empty");
  await page.route("**/api/sessions/*/attachments", (route) =>
    route.fulfill({
      status: 201,
      contentType: "application/json",
      body: JSON.stringify({
        id: "att-2",
        name: "notes.txt",
        mime: "text/plain; charset=utf-8",
        bytes: 6,
      }),
    }),
  );
  const messages: unknown[] = [];
  page.on("request", (sent) => {
    if (sent.method() === "POST" && sent.url().includes("/messages")) {
      messages.push(sent.postDataJSON());
    }
  });

  await attach(page, "notes.txt", "text/plain; charset=utf-8", "hello\n");
  await expect(page.getByTestId("composer-attachment")).toBeVisible();
  await page.getByTestId("composer-send").click();

  await expect
    .poll(() => messages.length, { timeout: 10_000 })
    .toBeGreaterThan(0);
  expect(messages[0]).toMatchObject({ content: "", attachments: ["att-2"] });
});

test("上传失败 fail-loud：报原因、不发送、附件留在框里", async ({ page, request }) => {
  await mockProviders(page, true);
  await open(page, request, "ws-attach-fail");
  await page.route("**/api/sessions/*/attachments", (route) =>
    route.fulfill({
      status: 413,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "ATTACHMENT_TOO_LARGE", detail: "附件超过 20 MiB 上限" },
      }),
    }),
  );
  const messages: unknown[] = [];
  page.on("request", (sent) => {
    if (sent.method() === "POST" && sent.url().includes("/messages")) {
      messages.push(sent.postDataJSON());
    }
  });

  await attach(page, "notes.txt", "text/plain", "hello\n");
  await expect(page.getByTestId("composer-attachment")).toBeVisible();

  const input = page.getByTestId("composer-input");
  await input.fill("这条不该发出去");
  await input.press("Enter");

  const notice = page.getByTestId("composer-attachment-error");
  await expect(notice).toContainText("附件上传失败");
  await expect(notice).toContainText("附件超过 20 MiB 上限");
  expect(messages).toHaveLength(0);
  await expect(page.getByTestId("composer-attachment")).toHaveAttribute("data-state", "failed");
  await expect(input).toHaveValue("这条不该发出去");
});

test("视觉未勾选时图片被拦截；PDF/DOCX 一律提示不支持", async ({ page, request }) => {
  await mockProviders(page, false);
  await open(page, request, "ws-attach-vision");

  await attach(page, "shot.png", "image/png", PNG);
  await expect(page.getByTestId("composer-attachment-error")).toContainText("未开启视觉");
  await expect(page.getByTestId("composer-attachment")).toHaveCount(0);

  await attach(page, "spec.pdf", "application/pdf", "%PDF-1.7");
  await expect(page.getByTestId("composer-attachment-error")).toContainText("不支持 PDF / DOCX");
  await expect(page.getByTestId("composer-attachment")).toHaveCount(0);
});

test("拖拽文件入框：提示出现，落下后成为 tag", async ({ page, request }) => {
  await mockProviders(page, false);
  await open(page, request, "ws-attach-drop");

  const dataTransfer = await page.evaluateHandle(() => new DataTransfer());
  await dataTransfer.evaluate((transfer) => {
    transfer.items.add(new File(["drop\n"], "drop.md", { type: "text/markdown" }));
  });
  const card = page.getByTestId("composer-card");
  await card.dispatchEvent("dragover", { dataTransfer });
  await expect(page.getByTestId("composer-drop-hint")).toBeVisible();
  await card.dispatchEvent("drop", { dataTransfer });

  await expect(page.getByTestId("composer-attachment")).toContainText("drop.md");
  await expect(page.getByTestId("composer-drop-hint")).toHaveCount(0);
});

test("阈值内的 PNG 原样上传：mime、文件名与字节都不变", async ({ page, request }) => {
  await mockProviders(page, true);
  await open(page, request, "ws-attach-original");
  await page.route("**/api/sessions/*/attachments", (route) =>
    route.fulfill({
      status: 201,
      contentType: "application/json",
      body: JSON.stringify({ id: "att-3", name: "shot.png", mime: "image/png", bytes: PNG.length }),
    }),
  );
  const uploads: { name: string; type: string; body: Buffer | null }[] = [];
  page.on("request", (sent) => {
    if (sent.method() === "POST" && sent.url().includes("/attachments")) {
      uploads.push({
        name: sent.headers()["x-attachment-name"] ?? "",
        type: sent.headers()["content-type"] ?? "",
        body: sent.postDataBuffer(),
      });
    }
  });

  await attach(page, "shot.png", "image/png", PNG);
  await expect(page.getByTestId("composer-attachment")).toContainText("shot.png");
  const input = page.getByTestId("composer-input");
  await input.fill("原图上传");
  await input.press("Enter");

  await expect.poll(() => uploads.length, { timeout: 10_000 }).toBe(1);
  expect(uploads[0]!.name).toBe("shot.png");
  expect(uploads[0]!.type).toBe("image/png");
  expect(uploads[0]!.body?.equals(PNG)).toBe(true);
});

test("截图：1440 / 720 的 tag 行与拒绝提示", async ({ page, request }) => {
  test.setTimeout(90_000);
  mkdirSync(OUT, { recursive: true });
  await mockProviders(page, true);
  await open(page, request, "ws-attach-shots");

  await attach(page, "design-notes.txt", "text/plain", "x".repeat(6349));
  await attach(page, "screenshot.png", "image/png", PNG);
  await expect(page.getByTestId("composer-attachment")).toHaveCount(2);
  await attach(page, "spec.pdf", "application/pdf", "%PDF-1.7");
  await expect(page.getByTestId("composer-attachment-error")).toContainText("不支持 PDF / DOCX");
  await page.getByTestId("composer-input").fill("把这些附件一起发给模型");

  for (const width of [1440, 720] as const) {
    await page.setViewportSize({ width, height: 900 });
    await page.waitForTimeout(250);
    await page.screenshot({ path: `${OUT}/attachments-${width}.png` });
  }
});
