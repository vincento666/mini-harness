import { resolve } from "node:path";

import { createAdapter } from "./adapter.js";

createAdapter(resolve(process.env.SCHEDULE_WORKBENCH_ROOT ?? ".local-data/default-workspace")).listen(
  Number(process.env.SCHEDULE_ADAPTER_PORT ?? 3210),
  "127.0.0.1",
);
