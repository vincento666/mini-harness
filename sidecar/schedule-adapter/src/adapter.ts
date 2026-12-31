import { randomUUID } from "node:crypto";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { join } from "node:path";

import {
  ScheduleError,
  commitWrite,
  exportWorkspace,
  getActiveTimer,
  getItem,
  listItems,
  listProjects,
  readJsonIfExists,
  redo,
  todayInTimeZone,
  undo,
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
  const buffer: { revision: number; event: string; data: unknown }[] = [];
  const clients = new Set<ServerResponse>();

  function writeEvent(res: ServerResponse, event: string, data: unknown, rev: number): void {
    res.write(`id: ${epoch}:${rev}\nevent: ${event}\ndata: ${JSON.stringify({ ...(data as object), epoch, revision: rev })}\n\n`);
  }

  function emit(event: string, data: unknown): void {
    buffer.push({ revision, event, data });
    if (buffer.length > 64) {
      buffer.shift();
    }
    for (const client of clients) {
      writeEvent(client, event, data, revision);
    }
  }

  function stream(req: IncomingMessage, res: ServerResponse): void {
    res.writeHead(200, {
      "Content-Type": "text/event-stream",
      "X-Schedule-Epoch": epoch,
      "X-Schedule-Revision": String(revision),
    });
    const header = req.headers["last-event-id"];
    if (header !== undefined) {
      const [lastEpoch, lastRaw] = String(header).split(":");
      const lastRevision = Number(lastRaw);
      const oldest = buffer[0]?.revision ?? revision + 1;
      const gap =
        lastEpoch !== epoch ||
        !Number.isFinite(lastRevision) ||
        lastRevision > revision ||
        (lastRevision < revision && oldest > lastRevision + 1);
      if (gap) {
        writeEvent(res, "schedule/resync", { requiresResync: true }, revision);
      } else {
        for (const entry of buffer) {
          if (entry.revision > lastRevision) {
            writeEvent(res, entry.event, entry.data, entry.revision);
          }
        }
      }
    }
    writeEvent(res, "schedule/ready", { requiresResync: false }, revision);
    clients.add(res);
    req.on("close", () => {
      clients.delete(res);
    });
  }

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
    "POST /schedule/projects": async (_id, payload) => {
      const { result, committed } = await commitWrite(root, "put_project", [payload]);
      return {
        status: 201,
        body: { project: result },
        changed: committed ? { entity: "project", action: "created", id: (result as { id: string }).id } : undefined,
      };
    },
    "PUT /schedule/projects/:id": async (id, payload) => {
      const { result, committed } = await commitWrite(root, "put_project", [{ ...payload, id }]);
      return {
        status: 200,
        body: { project: result },
        changed: committed ? { entity: "project", action: "updated", id: id as string } : undefined,
      };
    },
    "DELETE /schedule/projects/:id": async (id) => {
      const { result, committed } = await commitWrite(root, "delete_project", [id]);
      if (!result) {
        throw new ScheduleError("SCHEDULE_NOT_FOUND", "project not found");
      }
      return { status: 204, changed: committed ? { entity: "project", action: "deleted", id: id as string } : undefined };
    },
    "POST /schedule/stages": async (_id, payload) => {
      const { result, committed } = await commitWrite(root, "add_stage", [payload]);
      return {
        status: 201,
        body: { stage: result },
        changed: committed ? { entity: "stage", action: "created", id: (result as { id: string }).id } : undefined,
      };
    },
    "PUT /schedule/stages/:id": async (id, payload) => {
      const op =
        payload.title !== undefined
          ? "rename_stage"
          : payload.colorToken !== undefined
            ? "recolor_stage"
            : payload.direction !== undefined
              ? "move_stage"
              : payload.wipLimit !== undefined
                ? "set_stage_wip_limit"
                : null;
      if (op === null) {
        throw new ScheduleError("SCHEDULE_INVALID_INPUT", "expected title, colorToken, direction, or wipLimit");
      }
      const args = [id, payload.title ?? payload.colorToken ?? payload.direction ?? payload.wipLimit];
      const { result, committed } = await commitWrite(root, op, args);
      return {
        status: 200,
        body: op === "move_stage" ? { stages: result } : { stage: result },
        changed: committed ? { entity: "stage", action: op, id: id as string } : undefined,
      };
    },
    "DELETE /schedule/stages/:id": async (id) => {
      const { committed } = await commitWrite(root, "delete_stage", [id]);
      return { status: 204, changed: committed ? { entity: "stage", action: "deleted", id: id as string } : undefined };
    },
    "PATCH /schedule/workspace": async (_id, payload) => {
      const { aiWritePolicy: _ignored, ...patch } = payload;
      const ops: [string, unknown[]][] = [];
      if (patch.dailyCapacityMinutes !== undefined) {
        ops.push(["set_daily_capacity_minutes", [patch.dailyCapacityMinutes]]);
      }
      if (patch.weekStart !== undefined) {
        ops.push(["set_week_start", [patch.weekStart]]);
      }
      if (patch.enableTeam !== undefined) {
        ops.push(["enable_team_dimension", [patch.memberName ?? "Member"]]);
      }
      if (ops.length === 0) {
        throw new ScheduleError("SCHEDULE_INVALID_INPUT", "dailyCapacityMinutes, weekStart or enableTeam is required");
      }
      let workspace: unknown;
      let committed = false;
      for (const [op, args] of ops) {
        const reply = await commitWrite(root, op, args);
        workspace = reply.result;
        committed ||= reply.committed;
      }
      return {
        status: 200,
        body: { workspace },
        changed: committed ? { entity: "workspace", action: "updated", id: "workspace" } : undefined,
      };
    },
    "POST /schedule/timer/start": async (_id, payload) => {
      const { result, committed } = await commitWrite(root, "start_timer", [payload.itemId, payload.mode, new Date()]);
      return {
        status: 200,
        body: { activeTimer: (result as { activeTimer?: unknown }).activeTimer ?? null },
        changed: committed ? { entity: "timer", action: "started", id: String(payload.itemId) } : undefined,
      };
    },
    "POST /schedule/timer/pause": async () => {
      const { result, committed } = await commitWrite(root, "pause_timer", [new Date()]);
      return {
        status: 200,
        body: { activeTimer: (result as { activeTimer?: unknown }).activeTimer ?? null },
        changed: committed ? { entity: "timer", action: "paused", id: "" } : undefined,
      };
    },
    "POST /schedule/timer/resume": async () => {
      const { result, committed } = await commitWrite(root, "resume_timer", [new Date()]);
      return {
        status: 200,
        body: { activeTimer: (result as { activeTimer?: unknown }).activeTimer ?? null },
        changed: committed ? { entity: "timer", action: "resumed", id: "" } : undefined,
      };
    },
    "POST /schedule/timer/stop": async () => {
      const timer = await getActiveTimer(root);
      if (!timer) {
        throw new ScheduleError("SCHEDULE_CONFLICT", "no active timer");
      }
      const { committed } = await commitWrite(root, "stop_timer", [new Date()]);
      return {
        status: 200,
        body: { activeTimer: null, item: await getItem(root, timer.itemId) },
        changed: committed ? { entity: "timer", action: "stopped", id: timer.itemId } : undefined,
      };
    },
    "POST /schedule/import": async (_id, payload) => {
      const { result, committed } = await commitWrite(root, "import_workspace", [payload, join(root, "..", "backups")]);
      return {
        status: 200,
        body: { ok: true, backupDir: (result as { backupDir: string }).backupDir },
        changed: committed ? { entity: "workspace", action: "imported", id: "workspace" } : undefined,
      };
    },
    "POST /schedule/undo": async () => {
      const { op, ids } = await undo(root);
      return { status: 200, body: { op, ids }, changed: { entity: "undo", action: op, id: ids[0] ?? "" } };
    },
    "POST /schedule/redo": async () => {
      const { op, ids } = await redo(root);
      return { status: 200, body: { op, ids }, changed: { entity: "redo", action: op, id: ids[0] ?? "" } };
    },
  };

  return createServer((req, res) => {
    void (async () => {
      const path = (req.url ?? "/").split("?")[0] ?? "/";
      if (path === "/schedule/events") {
        stream(req, res);
        return;
      }
      const segments = path.split("/").filter(Boolean);
      const key = `${req.method} /${segments.join("/")}`;
      const route = routes[key] ?? routes[`${req.method} /${segments.slice(0, -1).join("/")}/:id`];
      if (!route) {
        throw new ScheduleError("SCHEDULE_NOT_FOUND", `no route for ${key}`);
      }
      const reply = await route(routes[key] ? undefined : segments.at(-1), await readBody(req));
      if (reply.changed) {
        revision += 1;
        emit("schedule/changed", { ...reply.changed, requiresResync: false });
      }
      send(res, reply.status, reply.body);
    })().catch((error: unknown) => fail(res, error));
  });
}
