import { randomUUID } from "node:crypto";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { join } from "node:path";

import {
  ScheduleError,
  commitWrite,
  exportWorkspace,
  getItem,
  listItems,
  listProjects,
  readJsonIfExists,
  todayInTimeZone,
  workspaceSchema,
} from "../vendor/core/src/index.js";

const CODES: Record<string, number> = {
  SCHEDULE_INVALID_INPUT: 400,
  SCHEDULE_ITEM_NOT_FOUND: 404,
  SCHEDULE_NOT_FOUND: 404,
  SCHEDULE_CONFLICT: 409,
  SCHEDULE_NOTHING_TO_UNDO: 409,
  SCHEDULE_NOTHING_TO_REDO: 409,
  SCHEDULE_UNAVAILABLE: 503,
  SCHEDULE_INTERNAL: 500,
};
const NOT_FOUND = ["item not found", "stage not found", "member not found"];
const CONFLICT = ["no active timer", "timer is already paused", "timer is not paused"];

type Reply = {
  status: number;
  body?: unknown;
  changed?: { entity: string; action: string; id: string } | undefined;
};

export function createAdapter(root: string) {
  const epoch = randomUUID();
  let revision = 0;

  function send(res: ServerResponse, status: number, payload?: unknown): void {
    const headers = { "X-Schedule-Epoch": epoch, "X-Schedule-Revision": String(revision) };
    res.writeHead(status, payload === undefined ? headers : { ...headers, "Content-Type": "application/json" });
    res.end(payload === undefined ? undefined : JSON.stringify(payload));
  }

  function fail(res: ServerResponse, error: unknown): void {
    const detail = error instanceof Error ? error.message : "internal error";
    const code =
      error instanceof ScheduleError
        ? error.code
        : error instanceof Error && (error.name === "ZodError" || error instanceof SyntaxError)
          ? "SCHEDULE_INVALID_INPUT"
          : NOT_FOUND.some((prefix) => detail.startsWith(prefix))
            ? "SCHEDULE_NOT_FOUND"
            : CONFLICT.includes(detail)
              ? "SCHEDULE_CONFLICT"
              : "SCHEDULE_INTERNAL";
    const status = CODES[code] ?? 500;
    send(res, status, {
      error: detail,
      errorDetail: { code, detail, retryable: status >= 500, field: null, details: null, epoch, revision },
    });
  }

  async function readBody(req: IncomingMessage): Promise<any> {
    let raw = "";
    for await (const chunk of req) {
      raw += chunk;
    }
    return raw ? JSON.parse(raw) : {};
  }

  async function state(): Promise<unknown> {
    const stored = await readJsonIfExists(join(root, "workspace.json"));
    if (!stored) {
      throw new ScheduleError("SCHEDULE_UNAVAILABLE", "workspace not found");
    }
    const workspace = workspaceSchema.parse(stored);
    const today = todayInTimeZone(new Date(), workspace.defaultTimeZone);
    const day = new Date(`${today}T00:00:00Z`);
    const weekday = day.getUTCDay();
    const offset = workspace.weekStart === "monday" ? (weekday === 0 ? 6 : weekday - 1) : weekday;
    const rangeStart = new Date(day.getTime() - offset * 86_400_000);
    const { canonical: items } = await listItems(root, false);
    return {
      workspace,
      today,
      rangeStart: rangeStart.toISOString().slice(0, 10),
      rangeEnd: new Date(rangeStart.getTime() + 27 * 86_400_000).toISOString().slice(0, 10),
      projects: await listProjects(root),
      items,
      stages: workspace.stages ?? [],
      activeTimer: workspace.activeTimer ?? null,
    };
  }

  const routes: Record<string, (id: string | undefined, payload: any) => Promise<Reply>> = {
    "GET /schedule/state": async () => ({ status: 200, body: await state() }),
    "GET /schedule/items/:id": async (id) => {
      const item = await getItem(root, id as string);
      if (!item) {
        throw new ScheduleError("SCHEDULE_ITEM_NOT_FOUND", "item not found");
      }
      return { status: 200, body: { item } };
    },
    "GET /schedule/export": async () => ({ status: 200, body: await exportWorkspace(root) }),
    "POST /schedule/items": async (_id, payload) => {
      const { expectedVersion: _ignored, inbox, ...rest } = payload;
      const input: Record<string, unknown> = { ...rest, id: rest.id ?? randomUUID() };
      if (inbox === true) {
        delete input.plainDate;
      }
      const { result, committed } = await commitWrite(root, "put_item", [input]);
      return {
        status: 201,
        body: { item: (result as { record: unknown }).record },
        changed: committed ? { entity: "item", action: "created", id: String(input.id) } : undefined,
      };
    },
    "PUT /schedule/items/:id": async (id, payload) => {
      const existing = await getItem(root, id as string);
      if (!existing) {
        throw new ScheduleError("SCHEDULE_ITEM_NOT_FOUND", "item not found");
      }
      const { expectedVersion: _ignored, inbox, ...patch } = payload;
      const merged: Record<string, unknown> = { ...existing, ...patch };
      for (const [key, value] of Object.entries(patch)) {
        if (value === null) {
          delete merged[key];
        }
      }
      if (patch.startsAt === null || patch.endsAt === null) {
        delete merged.startsAt;
        delete merged.endsAt;
      }
      if (inbox === true) {
        delete merged.plainDate;
      }
      const { result, committed } = await commitWrite(root, "put_item", [merged]);
      return {
        status: 200,
        body: { item: (result as { record: unknown }).record },
        changed: committed ? { entity: "item", action: "updated", id: id as string } : undefined,
      };
    },
    "DELETE /schedule/items/:id": async (id) => {
      const { result, committed } = await commitWrite(root, "delete_item", [id]);
      if (!result) {
        throw new ScheduleError("SCHEDULE_ITEM_NOT_FOUND", "item not found");
      }
      return { status: 204, changed: committed ? { entity: "item", action: "deleted", id: id as string } : undefined };
    },
  };

  return createServer((req, res) => {
    void (async () => {
      const segments = ((req.url ?? "/").split("?")[0] ?? "/").split("/").filter(Boolean);
      const key = `${req.method} /${segments.join("/")}`;
      const route = routes[key] ?? routes[`${req.method} /${segments.slice(0, -1).join("/")}/:id`];
      if (!route) {
        throw new ScheduleError("SCHEDULE_NOT_FOUND", `no route for ${key}`);
      }
      const reply = await route(routes[key] ? undefined : segments.at(-1), await readBody(req));
      if (reply.changed) {
        revision += 1;
      }
      send(res, reply.status, reply.body);
    })().catch((error: unknown) => fail(res, error));
  });
}
