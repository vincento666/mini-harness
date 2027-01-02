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
  weekStartSchema,
  workspaceSchema,
} from "../vendor/core/src/index.js";

const CODES: Record<string, number> = {
  SCHEDULE_INVALID_INPUT: 400,
  SCHEDULE_ITEM_NOT_FOUND: 404,
  SCHEDULE_NOT_FOUND: 404,
  SCHEDULE_CONFLICT: 409,
  SCHEDULE_VERSION_CONFLICT: 409,
  SCHEDULE_NOTHING_TO_UNDO: 409,
  SCHEDULE_NOTHING_TO_REDO: 409,
  SCHEDULE_UNDO_FAILED: 409,
  SCHEDULE_REDO_FAILED: 409,
  SCHEDULE_UNAVAILABLE: 503,
  SCHEDULE_INTERNAL: 500,
};
const NOT_FOUND = ["item not found", "stage not found", "member not found"];
const CONFLICT = ["no active timer", "timer is already paused", "timer is not paused"];
// A-8 落收件箱＝无日期条目：整段日期/时间一起清掉，否则 core 的 endsDate / 时间跨度规则会拒。
const DATE_FIELDS = ["plainDate", "endsDate", "startsAt", "endsAt"];

type Reply = {
  status: number;
  body?: unknown;
  changed?: { entity: string; action: string; id: string } | undefined;
};

/**
 * canonical 端点面（11 契约 §2，去前缀键）：`/api/*` 与 `/schedule/*` 两条前缀
 * 剥前缀后都落这张表，端点集合 MUST NOT 随前缀变化。
 * 漏一条端点不会立刻暴露——请求会落进「无路由」的 404／405（F2 那类症状），
 * 所以路由表建好后必须逐条对账，缺一条即启动失败。
 */
export const CANONICAL_ENDPOINTS: readonly string[] = [
  "GET /state",
  "GET /items/:id",
  "GET /export",
  "POST /items",
  "PUT /items/:id",
  "DELETE /items/:id",
  "POST /projects",
  "PUT /projects/:id",
  "DELETE /projects/:id",
  "POST /stages",
  "PUT /stages/:id",
  "DELETE /stages/:id",
  "PATCH /workspace",
  "POST /timer/start",
  "POST /timer/pause",
  "POST /timer/resume",
  "POST /timer/stop",
  "POST /import",
  "POST /undo",
  "POST /redo",
];

/** SSE 端点：不进路由表，由入口按前缀直接接管（两条前缀都开）。 */
export const CANONICAL_SSE_ENDPOINT = "GET /events";

/** 返回路由表未覆盖的 canonical 端点；空数组＝端点面完整。 */
export function missingCanonicalEndpoints(routeKeys: readonly string[]): string[] {
  const present = new Set(routeKeys);
  return CANONICAL_ENDPOINTS.filter((key) => !present.has(key));
}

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

  /** 每次已提交写 +1 revision 并发一条 changed（P4）；多写请求按次推进，不等整请求成功。 */
  function advance(entity: string, action: string, id: string): void {
    revision += 1;
    emit("schedule/changed", { entity, action, id, requiresResync: false });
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
    // CAS 冲突（core 副本 P8）与非法 expectedVersion 都带 field/details：
    // 11 契约 §2.1 的 errorDetail 形状要求这两项对客户端可见。
    const meta = error instanceof ScheduleError ? error.meta : undefined;
    send(res, status, {
      error: detail,
      errorDetail: {
        code,
        detail,
        retryable: status >= 500,
        field: meta?.field ?? null,
        details: meta?.details ?? null,
        epoch,
        revision,
      },
    });
  }

  /**
   * `expectedVersion` 的入参校验（11 契约 §2 / 08 契约 §3）：
   * 省略＝放弃乐观并发保护（保持 LWW）；给了就必须是非负正整数，
   * 非法值回 400 `SCHEDULE_INVALID_INPUT` 且零写入。
   */
  function parseExpectedVersion(raw: unknown): number | undefined {
    if (raw === undefined || raw === null) {
      return undefined;
    }
    const value = typeof raw === "string" ? Number(raw) : raw;
    if (typeof value !== "number" || !Number.isInteger(value) || value <= 0) {
      throw new ScheduleError(
        "SCHEDULE_INVALID_INPUT",
        "expectedVersion must be a positive integer",
        undefined,
        { field: "expectedVersion" },
      );
    }
    return value;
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

  const routes: Record<string, (id: string | undefined, payload: any, query: URLSearchParams) => Promise<Reply>> = {
    "GET /state": async () => ({ status: 200, body: await state() }),
    // 11 契约 §2「GET /schedule/items/{id}」：冻结源 workbench 无此路由（Next 只导出
    // PUT/DELETE，对 GET 回 405），适配层用 core 副本自读补齐；缺项回 404 结构化错误。
    "GET /items/:id": async (id) => {
      const item = await getItem(root, id as string);
      if (!item) {
        throw new ScheduleError("SCHEDULE_ITEM_NOT_FOUND", "item not found");
      }
      return { status: 200, body: { item } };
    },
    "GET /export": async () => ({ status: 200, body: await exportWorkspace(root) }),
    "POST /items": async (_id, payload) => {
      // 创建态不适用 expectedVersion：带了即 400，不静默忽略（否则调用方会误以为有保护）。
      if (payload.expectedVersion !== undefined && payload.expectedVersion !== null) {
        throw new ScheduleError(
          "SCHEDULE_INVALID_INPUT",
          "expectedVersion is not applicable to item creation",
          undefined,
          { field: "expectedVersion" },
        );
      }
      const { inbox, ...rest } = payload;
      const input: Record<string, unknown> = { ...rest, id: rest.id ?? randomUUID() };
      if (inbox === true) {
        for (const key of DATE_FIELDS) {
          delete input[key];
        }
      }
      const { result, committed } = await commitWrite(root, "put_item", [input]);
      return {
        status: 201,
        body: { item: (result as { record: unknown }).record },
        changed: committed ? { entity: "item", action: "created", id: String(input.id) } : undefined,
      };
    },
    "PUT /items/:id": async (id, payload) => {
      const existing = await getItem(root, id as string);
      if (!existing) {
        throw new ScheduleError("SCHEDULE_ITEM_NOT_FOUND", "item not found");
      }
      const expectedVersion = parseExpectedVersion(payload.expectedVersion);
      const { expectedVersion: _claimed, inbox, ...patch } = payload;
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
        for (const key of DATE_FIELDS) {
          delete merged[key];
        }
      }
      // 路径 id 永远胜出：冻结源 PUT 不读 body.id，body 带别的 id 不得新建条目。
      merged.id = id as string;
      // 比较与写都在 core 副本的 per-root 串行队列内（补丁 P8）——适配层不做前置比较。
      const { result, committed } = await commitWrite(root, "put_item", [merged, expectedVersion]);
      return {
        status: 200,
        body: { item: (result as { record: unknown }).record },
        changed: committed ? { entity: "item", action: "updated", id: id as string } : undefined,
      };
    },
    "DELETE /items/:id": async (id, _payload, query) => {
      const expectedVersion = parseExpectedVersion(query.get("expectedVersion") ?? undefined);
      const { result, committed } = await commitWrite(root, "delete_item", [id, expectedVersion]);
      if (!result) {
        throw new ScheduleError("SCHEDULE_ITEM_NOT_FOUND", "item not found");
      }
      return { status: 204, changed: committed ? { entity: "item", action: "deleted", id: id as string } : undefined };
    },
    "POST /projects": async (_id, payload) => {
      const { result, committed } = await commitWrite(root, "put_project", [payload]);
      return {
        status: 201,
        body: { project: result },
        changed: committed ? { entity: "project", action: "created", id: (result as { id: string }).id } : undefined,
      };
    },
    "PUT /projects/:id": async (id, payload) => {
      const { result, committed } = await commitWrite(root, "put_project", [{ ...payload, id }]);
      return {
        status: 200,
        body: { project: result },
        changed: committed ? { entity: "project", action: "updated", id: id as string } : undefined,
      };
    },
    "DELETE /projects/:id": async (id) => {
      const { result, committed } = await commitWrite(root, "delete_project", [id]);
      if (!result) {
        throw new ScheduleError("SCHEDULE_NOT_FOUND", "project not found");
      }
      return { status: 204, changed: committed ? { entity: "project", action: "deleted", id: id as string } : undefined };
    },
    "POST /stages": async (_id, payload) => {
      const { result, committed } = await commitWrite(root, "add_stage", [payload]);
      return {
        status: 201,
        body: { stage: result },
        changed: committed ? { entity: "stage", action: "created", id: (result as { id: string }).id } : undefined,
      };
    },
    "PUT /stages/:id": async (id, payload) => {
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
    "DELETE /stages/:id": async (id) => {
      const { committed } = await commitWrite(root, "delete_stage", [id]);
      return { status: 204, changed: committed ? { entity: "stage", action: "deleted", id: id as string } : undefined };
    },
    "PATCH /workspace": async (_id, payload) => {
      const { aiWritePolicy: _ignored, ...patch } = payload;
      // 冻结源 web/app/api/workspace/route.ts：三个可写字段先全部校验再写——被拒的 PATCH 不动工作区。
      const ops: [string, unknown[]][] = [];
      if (patch.dailyCapacityMinutes !== undefined) {
        const minutes = patch.dailyCapacityMinutes;
        if (typeof minutes !== "number" || !Number.isInteger(minutes) || minutes <= 0) {
          throw new ScheduleError("SCHEDULE_INVALID_INPUT", "dailyCapacityMinutes must be a positive integer");
        }
        ops.push(["set_daily_capacity_minutes", [minutes]]);
      }
      if (patch.weekStart !== undefined) {
        if (!weekStartSchema.safeParse(patch.weekStart).success) {
          throw new ScheduleError("SCHEDULE_INVALID_INPUT", "weekStart must be monday or sunday");
        }
        ops.push(["set_week_start", [patch.weekStart]]);
      }
      if (patch.enableTeam !== undefined) {
        if (patch.enableTeam !== true) {
          throw new ScheduleError("SCHEDULE_INVALID_INPUT", "enableTeam must be true");
        }
        const rawName = patch.memberName === undefined ? "Member" : patch.memberName;
        if (typeof rawName !== "string" || !rawName.trim()) {
          throw new ScheduleError("SCHEDULE_INVALID_INPUT", "memberName must be a non-empty string");
        }
        ops.push(["enable_team_dimension", [rawName.trim()]]);
      }
      if (ops.length === 0) {
        throw new ScheduleError("SCHEDULE_INVALID_INPUT", "dailyCapacityMinutes, weekStart or enableTeam is required");
      }
      let workspace: unknown;
      for (const [op, args] of ops) {
        const reply = await commitWrite(root, op, args);
        workspace = reply.result;
        if (reply.committed) {
          advance("workspace", "updated", "workspace");
        }
      }
      return { status: 200, body: { workspace } };
    },
    "POST /timer/start": async (_id, payload) => {
      const { result, committed } = await commitWrite(root, "start_timer", [payload.itemId, payload.mode, new Date()]);
      return {
        status: 200,
        body: { activeTimer: (result as { activeTimer?: unknown }).activeTimer ?? null },
        changed: committed ? { entity: "timer", action: "started", id: String(payload.itemId) } : undefined,
      };
    },
    "POST /timer/pause": async () => {
      const { result, committed } = await commitWrite(root, "pause_timer", [new Date()]);
      return {
        status: 200,
        body: { activeTimer: (result as { activeTimer?: unknown }).activeTimer ?? null },
        changed: committed ? { entity: "timer", action: "paused", id: "" } : undefined,
      };
    },
    "POST /timer/resume": async () => {
      const { result, committed } = await commitWrite(root, "resume_timer", [new Date()]);
      return {
        status: 200,
        body: { activeTimer: (result as { activeTimer?: unknown }).activeTimer ?? null },
        changed: committed ? { entity: "timer", action: "resumed", id: "" } : undefined,
      };
    },
    "POST /timer/stop": async () => {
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
    "POST /import": async (_id, payload) => {
      const { result, committed } = await commitWrite(root, "import_workspace", [payload, join(root, "..", "backups")]);
      return {
        status: 200,
        body: { ok: true, backupDir: (result as { backupDir: string }).backupDir },
        changed: committed ? { entity: "workspace", action: "imported", id: "workspace" } : undefined,
      };
    },
    "POST /undo": async () => {
      const { op, ids } = await undo(root);
      return { status: 200, body: { op, ids }, changed: { entity: "undo", action: op, id: ids[0] ?? "" } };
    },
    "POST /redo": async () => {
      const { op, ids } = await redo(root);
      return { status: 200, body: { op, ids }, changed: { entity: "redo", action: op, id: ids[0] ?? "" } };
    },
  };

  // 端点面自检：路由表漏一条 canonical 端点 → 启动即失败，而不是等线上请求落成
  // 404／405（F2 的症状就是「某条端点不在表里」）。
  const missing = missingCanonicalEndpoints(Object.keys(routes));
  if (missing.length > 0) {
    throw new Error(`适配进程路由表缺 canonical 端点：${missing.join(", ")}`);
  }

  return createServer((req, res) => {
    void (async () => {
      // 查询串必须解析：DELETE 的 `expectedVersion` 走查询参数（08 契约 §2）。
      const url = new URL(req.url ?? "/", "http://127.0.0.1");
      const path = url.pathname;
      const query = url.searchParams;
      const segments = path.split("/").filter(Boolean);
      // canonical 上游路径是 /api/*；旧的 /schedule/* 兼容入口同时保留，两条前缀落到同一张路由表。
      const prefix = segments[0];
      if (prefix !== "api" && prefix !== "schedule") {
        throw new ScheduleError("SCHEDULE_NOT_FOUND", `no route for ${req.method} ${path}`);
      }
      const tail = segments.slice(1);
      if (tail.length === 1 && `/${tail[0]}` === CANONICAL_SSE_ENDPOINT.slice("GET ".length)) {
        stream(req, res);
        return;
      }
      const key = `${req.method} /${tail.join("/")}`;
      const route = routes[key] ?? routes[`${req.method} /${tail.slice(0, -1).join("/")}/:id`];
      if (!route) {
        throw new ScheduleError("SCHEDULE_NOT_FOUND", `no route for ${key}`);
      }
      const reply = await route(routes[key] ? undefined : tail.at(-1), await readBody(req), query);
      if (reply.changed) {
        advance(reply.changed.entity, reply.changed.action, reply.changed.id);
      }
      send(res, reply.status, reply.body);
    })().catch((error: unknown) => fail(res, error));
  });
}
