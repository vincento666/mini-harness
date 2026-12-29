// 最小类型切片：来源 schedule-workbench web/app/fixtures.ts 的 FixtureNode，
// 供 core/ 下纯函数库使用；不在这里引入 zod 或工作区 schema。
export type FixtureNodeKind = "milestone" | "task" | "time_block";
export type FixtureNodeStatus = "planned" | "in_progress" | "done";

export interface FixtureNode {
  id: string;
  projectId: string;
  title: string;
  kind: FixtureNodeKind;
  status: FixtureNodeStatus;
  date: string; // plainDate YYYY-MM-DD
  stageId?: string;
  startsAt?: string; // local wall-clock HH:mm, time_block only
  endsAt?: string;
  updatedAt?: string; // ISO datetime from the API payload
  actualMinutes?: string | number;
  estimatedMinutes?: number;
  endsDate?: string;
  timelineRank?: string;
  assigneeId?: string;
}
