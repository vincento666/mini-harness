import { useEffect, useMemo, useRef, useState } from "react";
import {
  extensionOf,
  formatBytes,
  MAX_ATTACHMENTS,
  prepareAttachment,
  type AttachmentKind,
} from "../core/attachments";
import {
  effortLabel,
  effortLevelsFor,
  modelOptions,
  providerOptions,
  type ModelOption,
} from "../core/model-menu";
import {
  currentPermission,
  modeOf,
  permissionLabel,
  PERMISSION_MODE_LABEL,
  type PermissionAxes,
} from "../core/permission";
import { pendingInteractions, remainingSeconds } from "../core/pending";
import { sessionProgress } from "../core/phases";
import { providerVision } from "../core/provider-presets";
import { currentSelection, type ModelSelection } from "../core/session-view";
import {
  normalizePath,
  PRESET_AXES,
  type Preset,
  type SessionOverrides,
  type SessionProviderOverride,
} from "../core/workspaces";
import { desktopBridge } from "../runtime/desktop";
import { useAppStore } from "../stores/app";
import Dialog from "./Dialog";
import Icon, { type IconName } from "./icons";
import ProviderIcon from "./ProviderIcon";
import KapokIcon from "./KapokIcon";
import Popover from "./Popover";
import UsageBar from "./UsageBar";

const PERMISSION_OPTIONS: readonly { mode: Preset; icon: IconName }[] = [
  { mode: "readonly", icon: "shield" },
  { mode: "standard", icon: "edit" },
  { mode: "full", icon: "unlock" },
];

const FULL_REASON = "完全访问未开放，需要服务端开启相应权限";

/** 工作区 chip 的文字：优先用分组标题，没有标题就用目录名。 */
function baseNameOf(path: string): string {
  return path.split("/").filter((segment) => segment !== "").at(-1) ?? path;
}

/** composer 里一条附件：本地校验/压缩通过就进列表，上传在发送时做。 */
interface ComposerAttachment {
  localId: string;
  file: File;
  /** 降级副本（WebP→PNG、PNG→JPEG）：发送时先传它，把 id 写进主文件的上传头。 */
  fallback?: File;
  /** 展示名：保留原始（可能是中文）文件名；上传头里用 ASCII 安全名。 */
  displayName: string;
  kind: AttachmentKind;
  size: number;
  status: "ready" | "uploading" | "failed";
  /** 已上传成功的宿主 id：重试时不再重复上传。 */
  remoteId?: string;
  error?: string;
}

/** tag 第一行是文件名，第二行是「PNG · 6.2 KB」这类类型与大小。 */
function attachmentMeta(item: ComposerAttachment): string {
  const ext = extensionOf(item.file.name);
  return `${ext === "" ? "FILE" : ext.toUpperCase()} · ${formatBytes(item.size)}`;
}

/** 门户还没建会话：模型选择先存在本地，建会话时随请求体交给宿主。 */
interface PortalModelChoice {
  body: Record<string, unknown>;
  /** 宿主 provider 记录的 id；设置档案的选择为 null。 */
  providerId: string | null;
}

function portalProviderOverride(choice: PortalModelChoice): SessionProviderOverride {
  if (choice.providerId !== null) return { provider_id: choice.providerId };
  const body = choice.body;
  return {
    provider: typeof body.provider === "string" ? body.provider : "",
    model: typeof body.model === "string" ? body.model : undefined,
    base_url: typeof body.base_url === "string" ? body.base_url : undefined,
    api_key_env: typeof body.api_key_env === "string" ? body.api_key_env : undefined,
    window: typeof body.window === "number" ? body.window : undefined,
    reserve: typeof body.reserve === "number" ? body.reserve : undefined,
    reasoning_effort:
      typeof body.reasoning_effort === "string" ? body.reasoning_effort : undefined,
  };
}

export default function Composer() {
  const currentSessionId = useAppStore((state) => state.currentSessionId);
  const sessions = useAppStore((state) => state.sessions);
  const createSessionInWorkspace = useAppStore((state) => state.createSessionInWorkspace);
  const sendMessage = useAppStore((state) => state.sendMessage);
  const uploadAttachment = useAppStore((state) => state.uploadAttachment);
  const runCommand = useAppStore((state) => state.runCommand);
  const cancelTurn = useAppStore((state) => state.cancelTurn);
  const loadCommands = useAppStore((state) => state.loadCommands);
  const commands = useAppStore((state) => state.commands);
  const commandsError = useAppStore((state) => state.commandsError);
  const composerError = useAppStore((state) => state.composerError);
  const draft = useAppStore((state) =>
    currentSessionId === null ? undefined : state.drafts[currentSessionId],
  );
  const setDraft = useAppStore((state) => state.setDraft);
  const cancelling = useAppStore((state) => state.cancelling);
  const resuming = useAppStore((state) => state.resuming);
  const resumeError = useAppStore((state) => state.resumeError);
  const resumeSession = useAppStore((state) => state.resumeSession);
  const projection = useAppStore((state) => state.projection);
  const replay = useAppStore((state) => state.replay);
  const usageRecords = replay.active
    ? projection.records.filter((record) => record.seq <= (replay.cursor ?? -1))
    : projection.records;
  const health = useAppStore((state) => state.health);
  const nowMs = useAppStore((state) => state.nowMs);
  const interactionError = useAppStore((state) => state.interactionError);
  const decideApproval = useAppStore((state) => state.decideApproval);
  const decidedApprovals = useAppStore((state) => state.decidedApprovals);
  const answerQuestion = useAppStore((state) => state.answerQuestion);
  const focusComposerNonce = useAppStore((state) => state.focusComposerNonce);
  const settings = useAppStore((state) => state.settings);
  const modelSwitch = useAppStore((state) => state.modelSwitch);
  const modelError = useAppStore((state) => state.modelError);
  const modelNotice = useAppStore((state) => state.modelNotice);
  const switchModel = useAppStore((state) => state.switchModel);
  const effortCatalog = useAppStore((state) => state.effortCatalog);
  const loadEfforts = useAppStore((state) => state.loadEfforts);
  const saveProviderEffort = useAppStore((state) => state.saveProviderEffort);
  const setSettingsOpen = useAppStore((state) => state.setSettingsOpen);
  const permissionSwitch = useAppStore((state) => state.permissionSwitch);
  const permissionError = useAppStore((state) => state.permissionError);
  const switchPermission = useAppStore((state) => state.switchPermission);
  const workspaces = useAppStore((state) => state.workspaceState.workspaces);
  const providers = useAppStore((state) => state.providers);
  const selectedWorkspaceId = useAppStore((state) => state.selectedWorkspaceId);
  const selectWorkspace = useAppStore((state) => state.selectWorkspace);
  const createWorkspace = useAppStore((state) => state.createWorkspace);
  /** 桌面壳才有原生目录选择器；浏览器里这个菜单项不出现。 */
  const picker = desktopBridge();

  const [value, setValue] = useState(draft?.text ?? "");
  const [menu, setMenu] = useState<{
    kind: "model" | "permission" | "more" | "workspace";
    anchor: DOMRect;
  } | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirmChecked, setConfirmChecked] = useState(false);
  /** 门户还没有会话：模型与权限先落在本地，建会话时一并交给宿主。 */
  const [portalModel, setPortalModel] = useState<PortalModelChoice | null>(null);
  const [portalPermission, setPortalPermission] = useState<Preset | null>(null);
  const [attachments, setAttachments] = useState<ComposerAttachment[]>([]);
  const [attachmentNotice, setAttachmentNotice] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const nextAttachmentId = useRef(1);
  const fileRef = useRef<HTMLInputElement>(null);
  const modelOpen = menu?.kind === "model";
  /** 「推理等级」展开态：只在模型菜单里用，随菜单一起关闭。 */
  const [effortOpen, setEffortOpen] = useState(false);
  const permissionOpen = menu?.kind === "permission";
  const moreOpen = menu?.kind === "more";
  const workspaceOpen = menu?.kind === "workspace";
  const [activeCommand, setActiveCommand] = useState(0);
  const [busy, setBusy] = useState(false);
  const [dismissed, setDismissed] = useState<Set<string>>(new Set());
  const [answer, setAnswer] = useState("");
  const [atDismissed, setAtDismissed] = useState(false);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const barRef = useRef<HTMLButtonElement>(null);
  const receivedAtRef = useRef<Map<string, number>>(new Map());

  const pendingList = useMemo(
    () =>
      pendingInteractions(projection.records).filter(
        (item) => !dismissed.has(item.id) && !decidedApprovals.has(item.id),
      ),
    [projection.records, dismissed, decidedApprovals],
  );
  const pending = pendingList[0] ?? null;
  const pendingId = pending?.id ?? null;

  useEffect(() => {
    setDismissed(new Set());
    setAnswer("");
  }, [currentSessionId]);

  useEffect(() => {
    if (pendingId === null) return;
    if (!receivedAtRef.current.has(pendingId)) receivedAtRef.current.set(pendingId, Date.now());
  }, [pendingId]);

  useEffect(() => {
    if (pending === null) {
      inputRef.current?.focus();
      return;
    }
    barRef.current?.focus();
  }, [pending === null]);

  // 新建会话成功后把焦点交给 composer；组件不判断「是否刚建会话」。
  useEffect(() => {
    if (focusComposerNonce === 0) return;
    inputRef.current?.focus();
  }, [focusComposerNonce]);

  const sessionEntry = sessions.find((session) => session.session_id === currentSessionId);
  const status = sessionEntry?.status;
  const running = status === "running";
  const ended = status === "ended";
  const childReadOnly = (sessionEntry?.depth ?? 0) > 0;
  const readonly = ended || childReadOnly;
  const readonlyReason = childReadOnly ? "子代理会话（只读查看）" : "会话已结束";

  // 当前选择来自 durable 记录；已受理未落地的那一条盖在上面，并标注「待下一轮生效」。
  const appliedSelection = currentSelection(projection.records);
  const pendingModel =
    modelSwitch !== null && modelSwitch.sessionId === currentSessionId ? modelSwitch : null;
  const modelApplied =
    pendingModel !== null &&
    projection.records.some(
      (record) => record.type === "model/request" && record.seq > pendingModel.sinceSeq,
    );
  // 门户选择只活在本地：没有 durable 记录可读，等建会话时再交给宿主。
  const portalSelection: ModelSelection | null =
    portalModel === null
      ? null
      : {
          provider:
            typeof portalModel.body.provider === "string" ? portalModel.body.provider : "",
          model: typeof portalModel.body.model === "string" ? portalModel.body.model : null,
          base_url:
            typeof portalModel.body.base_url === "string" ? portalModel.body.base_url : null,
          api_key_env: null,
          window: null,
          reserve: null,
          fixture: null,
          reasoning_effort:
            typeof portalModel.body.reasoning_effort === "string"
              ? portalModel.body.reasoning_effort
              : null,
        };
  const shownModel =
    currentSessionId === null
      ? portalSelection
      : pendingModel !== null && !modelApplied
        ? pendingModel.selection
        : appliedSelection;
  const modelLabel =
    shownModel === null
      ? "选择模型"
      : shownModel.model === null
        ? shownModel.provider
        : `${shownModel.provider}/${shownModel.model}`;
  // 视觉开关跟当前会话的 provider 走；会话还没建时看默认 provider。
  const visionProvider =
    providers.find((item) => item.provider === shownModel?.provider) ??
    providers.find((item) => item.id === settings.default_provider_id) ??
    providers.find((item) => item.default) ??
    null;
  const visionEnabled =
    visionProvider === null ? false : providerVision(visionProvider, settings.providerVision);
  const options = useMemo(
    () => [...providerOptions(providers), ...modelOptions(settings.profiles)],
    [providers, settings.profiles],
  );
  const hasModelOptions = providers.length > 0 || settings.profiles.length > 0;
  // 推理等级：候选来自宿主目录（模型级实测优先），档位与显示名由同一份表给出。
  const effortSupport = effortLevelsFor(effortCatalog, shownModel?.provider ?? "", shownModel?.model ?? null);
  const currentEffort = shownModel?.reasoning_effort ?? null;
  /** 当前选择对应的宿主 provider 记录：选强度后要把值写回它（重启后仍然保留）。 */
  const activeProviderId =
    providers.find(
      (item) =>
        item.provider === shownModel?.provider &&
        item.model === (shownModel?.model ?? "") &&
        item.base_url === (shownModel?.base_url ?? ""),
    )?.id ?? null;

  /** 切模型/切强度都走同一条：成功后把生效档位写回 provider 记录。 */
  async function applyModel(body: Record<string, unknown>, providerId: string | null) {
    setMenu(null);
    setEffortOpen(false);
    const result = await switchModel(body);
    if (result !== "ok" || providerId === null) return;
    const applied = useAppStore.getState().modelSwitch?.selection.reasoning_effort ?? "";
    if (applied !== "") await saveProviderEffort(providerId, applied);
  }

  function pickModel(option: ModelOption) {
    const providerId = option.key.startsWith("provider:")
      ? option.key.slice("provider:".length)
      : null;
    if (currentSessionId !== null) {
      void applyModel(option.body, providerId);
      return;
    }
    setPortalModel({ body: option.body, providerId });
    setMenu(null);
    setEffortOpen(false);
  }

  function pickEffort(level: string) {
    if (currentSessionId !== null) {
      void applyModel({ reasoning_effort: level }, activeProviderId);
      return;
    }
    setPortalModel((current) =>
      current === null
        ? current
        : { ...current, body: { ...current.body, reasoning_effort: level } },
    );
    setMenu(null);
    setEffortOpen(false);
  }

  useEffect(() => {
    // 菜单每次打开都问一次目录：它是只读的静态表，便宜且不会让设置面卡死。
    if (menu?.kind === "model") void loadEfforts();
  }, [menu, loadEfforts]);

  // 工作区：会话工作区在宿主建会话时固定，composer 的切换只决定下一段会话落在哪。
  const sessionWorkspacePath = normalizePath(sessionEntry?.workspace ?? "");
  const sessionWorkspace =
    workspaces.find((item) => normalizePath(item.path) === sessionWorkspacePath) ?? null;
  const targetWorkspace = workspaces.find((item) => item.id === selectedWorkspaceId) ?? null;
  const workspaceLabel =
    currentSessionId !== null
      ? (sessionWorkspace?.title.trim() || baseNameOf(sessionWorkspacePath ?? "") || "未分组")
      : targetWorkspace === null
        ? "默认目录"
        : targetWorkspace.title.trim() || baseNameOf(targetWorkspace.path);

  async function pickWorkspace(id: string | null) {
    setMenu(null);
    if (currentSessionId === null) {
      selectWorkspace(id);
      return;
    }
    const path =
      id === null
        ? null
        : normalizePath(workspaces.find((item) => item.id === id)?.path ?? "");
    selectWorkspace(id);
    // 同一个工作区只改默认落点，不必新开一个会话。
    if (path === null ? sessionWorkspacePath === null : path === sessionWorkspacePath) return;
    await createSessionInWorkspace(id);
  }

  async function pickWorkspaceDirectory() {
    if (picker === null) return;
    const picked = await picker.pickDirectory();
    if (picked === null) return;
    const path = normalizePath(picked);
    if (path === null) return;
    await pickWorkspace(createWorkspace({ path, title: "" }));
  }

  // 当前权限来自 durable 记录；已受理未落地的那一条盖在上面并标「待生效」。
  const appliedPermission = currentPermission(projection.records);
  const pendingPermission =
    permissionSwitch !== null && permissionSwitch.sessionId === currentSessionId
      ? permissionSwitch
      : null;
  const permissionApplied =
    pendingPermission !== null &&
    projection.records.some(
      (record) => record.type === "turn/start" && record.seq > pendingPermission.sinceSeq,
    );
  const shownPermission: PermissionAxes | null =
    currentSessionId === null
      ? portalPermission === null
        ? null
        : PRESET_AXES[portalPermission]
      : pendingPermission !== null && !permissionApplied
        ? pendingPermission.permission
        : appliedPermission;
  const permissionMode = modeOf(
    shownPermission?.sandbox ?? null,
    shownPermission?.approval ?? null,
  );
  const fullAllowed =
    health?.capabilities?.allow_danger_full_access === true &&
    health?.capabilities?.allow_auto_approval === true;
  const permissionLocked = replay.active || readonly;

  async function pickPermission(mode: Preset) {
    setMenu(null);
    if (mode === permissionMode) return;
    if (mode === "full") {
      setConfirmChecked(false);
      setConfirmOpen(true);
      return;
    }
    if (currentSessionId === null) {
      setPortalPermission(mode);
      return;
    }
    await switchPermission(PRESET_AXES[mode]);
  }

  async function confirmFullAccess() {
    setConfirmOpen(false);
    if (currentSessionId === null) {
      setPortalPermission("full");
      return;
    }
    await switchPermission(PRESET_AXES.full);
  }

  const slashToken = value.startsWith("/") ? value.slice(1).split(/\s/, 1)[0] : null;
  const slashOpen = slashToken !== null && !value.includes(" ");
  const atMatch = /(?:^|\s)@(\S*)$/.exec(value);
  const atOpen = atMatch !== null && !atDismissed && !slashOpen;
  const matches = useMemo(() => {
    if (slashToken === null) return [];
    return commands.filter((command) => command.name.startsWith(slashToken)).slice(0, 8);
  }, [commands, slashToken]);

  useEffect(() => {
    if (currentSessionId === null) return;
    const textarea = inputRef.current;
    if (textarea === null) return;
    if (draft !== undefined) {
      setValue(draft.text);
      textarea.focus();
      textarea.setSelectionRange(draft.start, draft.end);
    }
  }, [currentSessionId]); // 只在换会话时恢复草稿，输入过程中的 value 由受控 state 管

  useEffect(() => {
    if (currentSessionId !== null && commands.length === 0 && commandsError === null) {
      void loadCommands();
    }
  }, [currentSessionId, commands.length, commandsError, loadCommands]);

  function updateDraft(next: string, start: number, end: number) {
    setValue(next);
    if (currentSessionId !== null) setDraft(currentSessionId, { text: next, start, end });
  }

  function clearDraft() {
    if (currentSessionId !== null) setDraft(currentSessionId, { text: "", start: 0, end: 0 });
    setValue("");
    setAtDismissed(true);
  }

  function pickCommand(name: string) {
    const next = `/${name} `;
    updateDraft(next, next.length, next.length);
    setActiveCommand(0);
    inputRef.current?.focus();
  }

  /** 选文件与拖拽共用：本地先校验/压缩，不通过就只给提示、不进 tag 行。 */
  async function addFiles(files: readonly File[]) {
    if (files.length === 0) return;
    setAttachmentNotice(null);
    const accepted: ComposerAttachment[] = [];
    const problems: string[] = [];
    const remaining = MAX_ATTACHMENTS - attachments.length;
    if (remaining <= 0) {
      setAttachmentNotice(`最多 ${MAX_ATTACHMENTS} 个附件，请先移除一个再添加`);
      return;
    }
    if (files.length > remaining) {
      problems.push(`最多 ${MAX_ATTACHMENTS} 个附件，已忽略 ${files.length - remaining} 个`);
    }
    for (const file of files.slice(0, remaining)) {
      const displayName = file.name;
      const prepared = await prepareAttachment(file, { vision: visionEnabled });
      if (!prepared.ok) {
        problems.push(prepared.message);
        continue;
      }
      accepted.push({
        localId: `a${nextAttachmentId.current++}`,
        file: prepared.attachment.file,
        fallback: prepared.attachment.fallback,
        displayName,
        kind: prepared.attachment.kind,
        size: prepared.attachment.size,
        status: "ready",
      });
    }
    if (accepted.length > 0) setAttachments((current) => [...current, ...accepted]);
    if (problems.length > 0) setAttachmentNotice(problems.join("；"));
  }

  function removeAttachment(localId: string) {
    setAttachments((current) => current.filter((item) => item.localId !== localId));
    setAttachmentNotice(null);
  }

  /** 发送前把没传过的附件逐个上传；任一失败就整体不发送（fail-loud）。 */
  async function uploadAll(sessionId: string): Promise<string[] | null> {
    setAttachmentNotice(null);
    const ids: string[] = [];
    const failures: string[] = [];
    for (const item of attachments) {
      if (item.remoteId !== undefined) {
        ids.push(item.remoteId);
        continue;
      }
      setAttachments((current) =>
        current.map((entry) =>
          entry.localId === item.localId ? { ...entry, status: "uploading" } : entry,
        ),
      );
      const result = await uploadAttachment(sessionId, item.file, item.fallback);
      if ("error" in result) {
        failures.push(`${item.file.name}：${result.error}`);
        setAttachments((current) =>
          current.map((entry) =>
            entry.localId === item.localId
              ? { ...entry, status: "failed", error: result.error }
              : entry,
          ),
        );
        continue;
      }
      ids.push(result.id);
      setAttachments((current) =>
        current.map((entry) =>
          entry.localId === item.localId
            ? { ...entry, status: "ready", remoteId: result.id, error: undefined }
            : entry,
        ),
      );
    }
    if (failures.length > 0) {
      // 不退回「仅本地标记」：消息不发，附件留在输入框里等重试或移除。
      setAttachmentNotice(`附件上传失败：${failures.join("；")}`);
      return null;
    }
    return ids;
  }

  async function submit() {
    const text = value.trim();
    setAtDismissed(true);
    if (readonly) return;
    // 纯附件消息合法（内核 content 可为空），但什么都没有就不发。
    if (text === "" && attachments.length === 0) return;
    if (attachments.length > 0 && text.startsWith("/")) {
      setAttachmentNotice("命令消息不支持附件，请先移除附件");
      return;
    }
    // 门户占位：没有会话时回车先建一个（走「新建会话」同一条链路），再把这条消息发出去。
    if (currentSessionId === null) {
      if (text.startsWith("/")) return;
      // 带附件时不把正文当首条消息交给建会话：先建会话，再上传、再发。
      const selection: SessionOverrides = {
        provider: portalModel === null ? undefined : portalProviderOverride(portalModel),
        permission: portalPermission === null ? undefined : PRESET_AXES[portalPermission],
      };
      const created = await createSessionInWorkspace(
        selectedWorkspaceId,
        attachments.length === 0 ? text : undefined,
        selection,
      );
      if (!created) return;
      const sessionId = useAppStore.getState().currentSessionId;
      if (sessionId === null) return;
      let ids: string[] = [];
      if (attachments.length > 0) {
        const uploaded = await uploadAll(sessionId);
        if (uploaded === null) return;
        ids = uploaded;
      }
      const result = await useAppStore.getState().sendMessage(text, ids);
      if (result === "sent" || result === "queued") {
        clearDraft();
        setAttachments([]);
      }
      return;
    }
    if (text.startsWith("/")) {
      const result = await runCommand(text);
      if (result === "done" || result === "queued") {
        clearDraft();
        inputRef.current?.focus();
      }
      return;
    }
    let ids: string[] = [];
    if (attachments.length > 0) {
      const uploaded = await uploadAll(currentSessionId);
      if (uploaded === null) return;
      ids = uploaded;
    }
    const result = await sendMessage(text, ids);
    if (result === "sent" || result === "queued") {
      clearDraft();
      setAttachments([]);
      inputRef.current?.focus();
    }
  }

  const timeoutSeconds = health?.capabilities?.approval_timeout_seconds ?? 300;
  const receivedAt = pendingId === null ? nowMs : (receivedAtRef.current.get(pendingId) ?? nowMs);
  const remaining = pending?.kind === "approval" ? remainingSeconds(timeoutSeconds, receivedAt, nowMs) : null;

  async function decide(decision: "approve" | "deny") {
    if (pending?.kind !== "approval") return;
    setBusy(true);
    // 受理成功由 store 的 decidedApprovals 立刻收起接管条：`approval/response` 要等工具
    // 跑完才落盘，期间留着会让人以为没生效而再点一次（第二次只会拿到 gone）。
    await decideApproval(pending.id, decision);
    setBusy(false);
  }

  async function submitAnswer(text: string) {
    if (pending?.kind !== "question") return;
    setBusy(true);
    const result = await answerQuestion(pending.id, text);
    setBusy(false);
    if (result === "gone" || result === "error" || result === "ok") {
      setDismissed((current) => new Set(current).add(pending.id));
      setAnswer("");
    }
  }

  function approvalTarget(): string | null {
    if (pending?.kind !== "approval") return null;
    const command = pending.args.command;
    const path = pending.args.file_path ?? pending.args.path;
    if (typeof command === "string") return command.split("\n")[0];
    if (typeof path === "string") return path;
    const task = pending.args.task;
    return typeof task === "string" ? task.split("\n")[0] : null;
  }

  const progress = sessionProgress(projection.records);
  // 状态条不再重复相位词：只报会话级进度（第 N 轮 · 第 M 步）。
  const liveText =
    pending === null
      ? running
        ? (progress ?? "正在处理")
        : null
      : pending.kind === "approval"
        ? `等待审批 · ${pending.name}`
        : "等待你的回答";
  const liveTone =
    pending !== null ? "pending" : running ? "running" : "idle";
  const insertAtCursor = (fragment: string) => {
    const textarea = inputRef.current;
    const start = textarea?.selectionStart ?? value.length;
    const end = textarea?.selectionEnd ?? value.length;
    const next = `${value.slice(0, start)}${fragment}${value.slice(end)}`;
    updateDraft(next, start + fragment.length, start + fragment.length);
    textarea?.focus();
  };
  const composerEnabled = !readonly && !replay.active && pending === null;

  return (
    <div className="composer-shell">
      {replay.active ? (
        <p data-testid="replay-composer-note" className="pb-2 text-xs text-amber-400">
          回放中，发送已禁用
        </p>
      ) : null}
      {resumeError === null ? null : (
        <div className="flex flex-wrap items-center gap-2 pb-2 text-xs text-red-400">
          <p data-testid="resume-error">{resumeError}</p>
          <button
            data-testid="resume-retry"
            type="button"
            disabled={resuming}
            className="btn ghost sm"
            onClick={() => {
              if (currentSessionId !== null) void resumeSession(currentSessionId);
            }}
          >
            重试
          </button>
        </div>
      )}
      {composerError !== null ? (
        <p data-testid="composer-error" className="pb-2 text-xs text-red-400">
          {composerError}
        </p>
      ) : null}
      {interactionError !== null ? (
        <p data-testid="interaction-error" className="pb-2 text-xs text-red-400">
          {interactionError}
        </p>
      ) : null}
      {permissionError === null ? null : (
        <p data-testid="permission-error" className="pb-2 text-xs text-red-400">
          {permissionError}
        </p>
      )}
      {modelError === null ? null : (
        <p data-testid="model-error" className="pb-2 text-xs text-red-400">
          {modelError}
        </p>
      )}

      {liveText === null ? null : (
        <div className="live-row" data-testid="live-latest" data-state={liveTone}>
          {liveTone === "running" ? (
            <span className="spin" aria-hidden="true" />
          ) : (
            <span className={`live-dot ${liveTone}`} aria-hidden="true" />
          )}
          <span className="mark" aria-hidden="true">
            <KapokIcon running={liveTone === "running"} />
          </span>
          <strong>mini-harness</strong>
          <span className="live-text">{liveText}</span>
          <span className="live-time">刚刚</span>
        </div>
      )}

      {pending !== null && !readonly ? (
        pending.kind === "approval" ? (
          <div data-testid="approval-bar" data-id={pending.id} className="approval">
            <div className="approval-main">
              <span className="approval-icon" aria-hidden="true">
                <Icon name="shield" size={17} />
              </span>
              <div>
                <div className="approval-title">需要你的审批</div>
                <p className="approval-desc">
                  工具 <code>{pending.name}</code> 请求
                  {approvalTarget() === null ? null : (
                    <>
                      {" "}
                      <code>{approvalTarget()}</code>
                    </>
                  )}
                  <span className="sep">·</span>沙箱：{permissionLabel(shownPermission)}
                  <span className="sep">·</span>审批：询问
                </p>
              </div>
            </div>
            <div className="approval-foot">
              <span data-testid="approval-timer" className="approval-timer">
                {remaining === null
                  ? `无限等待 · 已等待 ${Math.max(0, Math.floor((nowMs - receivedAt) / 1000))}s`
                  : remaining > 0
                    ? `剩余 ${remaining}s`
                    : "等待超时确认…"}
              </span>
              <div className="approval-actions">
                <button
                  ref={barRef}
                  type="button"
                  data-testid="approval-deny"
                  disabled={busy}
                  className="btn danger sm"
                  onClick={() => void decide("deny")}
                >
                  拒绝
                </button>
                <button
                  type="button"
                  data-testid="approval-approve"
                  disabled={busy}
                  className="btn primary sm"
                  onClick={() => void decide("approve")}
                >
                  批准
                </button>
              </div>
            </div>
          </div>
        ) : (
          <div data-testid="question-bar" data-id={pending.id} className="approval">
            <div className="approval-main">
              <span className="approval-icon" aria-hidden="true">
                <Icon name="shield" size={17} />
              </span>
              <div>
                <div className="approval-title">需要你的回答</div>
                <p data-testid="question-text" className="approval-desc">
                  {pending.question}
                </p>
              </div>
            </div>
            {pending.options.length === 0 ? null : (
              <div className="flex flex-wrap gap-2">
                {pending.options.map((option) => (
                  <button
                    key={option}
                    type="button"
                    data-testid="question-option"
                    disabled={busy}
                    className="btn secondary sm"
                    onClick={() => void submitAnswer(option)}
                  >
                    {option}
                  </button>
                ))}
              </div>
            )}
            <div className="flex gap-2">
              <input
                data-testid="question-input"
                value={answer}
                disabled={busy}
                onChange={(event) => setAnswer(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    void submitAnswer(answer);
                  }
                }}
                className="input min-w-0 flex-1"
                placeholder="输入回答，Enter 提交"
              />
              <button
                type="button"
                data-testid="question-submit"
                disabled={busy || answer.trim() === ""}
                className="btn primary sm"
                onClick={() => void submitAnswer(answer)}
              >
                回答
              </button>
            </div>
          </div>
        )
      ) : null}

      <div
        data-testid="composer-card"
        data-running={running ? "true" : undefined}
        data-dragover={dragging ? "true" : undefined}
        className="composer-card gap-3 rounded-panel bg-bubble"
        onDragOver={(event) => {
          if (!Array.from(event.dataTransfer.types).includes("Files")) return;
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={(event) => {
          // 只在离开整张卡时收起提示，穿过子元素不算。
          if (event.currentTarget.contains(event.relatedTarget as Node | null)) return;
          setDragging(false);
        }}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          void addFiles(Array.from(event.dataTransfer.files));
        }}
      >
        {dragging ? (
          <div className="attach-drop" data-testid="composer-drop-hint">
            松开以添加附件
          </div>
        ) : null}
        {attachmentNotice === null ? null : (
          <p data-testid="composer-attachment-error" className="attach-error" role="alert">
            {attachmentNotice}
          </p>
        )}
        {attachments.length === 0 ? null : (
          <div className="attach-row" data-testid="composer-attachments">
            {attachments.map((item) => (
              <div
                key={item.localId}
                className="attach"
                data-testid="composer-attachment"
                data-kind={item.kind}
                data-state={item.status}
                title={item.error ?? item.displayName}
              >
                <span className="attach-icon" aria-hidden="true">
                  <Icon name={item.kind === "image" ? "source" : "file"} size={14} />
                </span>
                <span className="attach-body">
                  <span className="attach-name">{item.displayName}</span>
                  <span className="attach-meta">{attachmentMeta(item)}</span>
                </span>
                <button
                  className="attach-x"
                  type="button"
                  aria-label={`移除附件 ${item.displayName}`}
                  onClick={() => removeAttachment(item.localId)}
                >
                  <Icon name="close" size={10} />
                </button>
              </div>
            ))}
          </div>
        )}
        <div className="relative">
          {slashOpen ? (
            <div
              data-testid="slash-panel"
              className="absolute bottom-full left-0 mb-2 w-80 rounded-lg border border-line-strong bg-surface-raised p-1 shadow-panel"
            >
              {commandsError !== null ? (
                <p className="px-2 py-1 text-xs text-red-400">{commandsError}</p>
              ) : matches.length === 0 ? (
                <p className="px-2 py-1 text-xs text-fg-muted">没有匹配的命令</p>
              ) : (
                matches.map((command, index) => (
                  <button
                    key={command.name}
                    type="button"
                    data-testid="slash-command"
                    data-name={command.name}
                    data-active={index === activeCommand}
                    className={`menu-item${index === activeCommand ? " selected" : ""}`}
                    onMouseDown={(event) => {
                      event.preventDefault();
                      pickCommand(command.name);
                    }}
                  >
                    <span className="grow">/{command.name}</span>
                    <span className="menu-detail">{command.description}</span>
                  </button>
                ))
              )}
            </div>
          ) : null}
          {atOpen ? (
            <div
              data-testid="at-hint"
              className="absolute bottom-full left-0 mb-2 max-w-sm rounded-lg border border-line-strong bg-surface-raised px-2 py-1 text-xs text-fg-secondary shadow-panel"
            >
              输入工作区内相对路径，模型会读取该文件
            </div>
          ) : null}
          <textarea
            ref={inputRef}
            data-testid="composer-input"
            rows={2}
            value={value}
            disabled={!composerEnabled}
            onChange={(event) => {
              const next = event.target.value;
              updateDraft(next, event.target.selectionStart, event.target.selectionEnd);
              setActiveCommand(0);
              setAtDismissed(false);
            }}
            onBlur={() => setAtDismissed(true)}
            onKeyDown={(event) => {
              if (atOpen && event.key === "Escape") {
                event.preventDefault();
                setAtDismissed(true);
                return;
              }
              if (slashOpen && matches.length > 0) {
                if (event.key === "ArrowDown") {
                  event.preventDefault();
                  setActiveCommand((index) => (index + 1) % matches.length);
                  return;
                }
                if (event.key === "ArrowUp") {
                  event.preventDefault();
                  setActiveCommand((index) => (index - 1 + matches.length) % matches.length);
                  return;
                }
                if (event.key === "Enter" && !event.shiftKey && !event.metaKey && !event.ctrlKey) {
                  event.preventDefault();
                  pickCommand(matches[activeCommand].name);
                  return;
                }
              }
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void submit();
              }
            }}
            className="composer-input min-h-9 pl-[14px] leading-6"
            placeholder={
              replay.active
                ? "回放中"
                : childReadOnly
                  ? "子代理会话（只读查看）"
                  : ended
                    ? resuming
                      ? "正在恢复会话…"
                      : "会话已结束"
                    : pending !== null
                      ? "审批完成后可继续输入（草稿已保留）"
                      : "输入消息，Enter 发送，Shift + Enter 换行，/ 唤起命令"
            }
          />
        </div>
        <div className="composer-tools justify-between gap-3">
          <div className="tools-left">
            <button
              data-testid="composer-more"
              type="button"
              className="tool-btn"
              aria-label="更多"
              title="添加附件与更多"
              aria-haspopup="menu"
              aria-expanded={moreOpen}
              onClick={(event) => {
                const anchor = event.currentTarget.getBoundingClientRect();
                setMenu((current) =>
                  current?.kind === "more" ? null : { kind: "more", anchor },
                );
              }}
            >
              <Icon name="plus" size={17} />
            </button>
            <button
              data-testid="workspace-select"
              type="button"
              aria-haspopup="menu"
              aria-expanded={workspaceOpen}
              aria-label={`工作区：${workspaceLabel}`}
              title={sessionWorkspacePath ?? targetWorkspace?.path ?? "宿主默认目录"}
              className="chip"
              onClick={(event) => {
                const anchor = event.currentTarget.getBoundingClientRect();
                setMenu((current) =>
                  current?.kind === "workspace" ? null : { kind: "workspace", anchor },
                );
              }}
            >
              <Icon name="folder" size={16} />
              <span data-testid="workspace-label" className="chip-label">
                {workspaceLabel}
              </span>
              <Icon name="chevron" size={12} className="chev text-fg-muted" />
            </button>
          </div>
          <div className="tools-right">
            <button
              data-testid="permission-select"
              type="button"
              aria-haspopup="menu"
              aria-expanded={permissionOpen}
              aria-label={`权限：${permissionLabel(shownPermission)}`}
              disabled={permissionLocked}
              title={
                readonly
                  ? `${readonlyReason}：无法切换权限（权限：${permissionLabel(shownPermission)}）`
                  : `权限：${permissionLabel(shownPermission)}`
              }
              className="chip"
              onClick={(event) => {
                const anchor = event.currentTarget.getBoundingClientRect();
                setMenu((current) =>
                  current?.kind === "permission" ? null : { kind: "permission", anchor },
                );
              }}
            >
              <Icon
                name={PERMISSION_OPTIONS.find((item) => item.mode === permissionMode)?.icon ?? "shield"}
                size={16}
              />
              <span data-testid="permission-label" className="chip-label">
                {permissionLabel(shownPermission)}
              </span>
              {pendingPermission !== null && !permissionApplied ? (
                <span data-testid="permission-pending" className="text-amber-400">
                  待生效
                </span>
              ) : null}
              <Icon
                name="chevron"
                size={12}
                className="chev text-fg-muted"
              />
            </button>
            <button
              data-testid="model-select"
              type="button"
              aria-haspopup="menu"
              aria-expanded={modelOpen}
              aria-label={`模型：${modelLabel}`}
              disabled={replay.active || readonly}
              title={
                readonly
                  ? `${readonlyReason}：无法切换模型（模型：${modelLabel}）`
                  : `模型：${modelLabel}`
              }
              className="chip"
              onClick={(event) => {
                const anchor = event.currentTarget.getBoundingClientRect();
                setMenu((current) =>
                  current?.kind === "model" ? null : { kind: "model", anchor },
                );
              }}
            >
              <Icon name="brain" size={16} />
              <span data-testid="model-label" className="chip-label">
                {modelLabel}
              </span>
              {pendingModel !== null && !modelApplied ? (
                <span data-testid="model-pending" className="text-amber-400">
                  待生效
                </span>
              ) : null}
              <Icon name="chevron" size={12} className="chev text-fg-muted" />
            </button>
            {readonly ? null : running ? (
              <button
                type="button"
                data-testid="composer-stop"
                aria-label={cancelling ? "正在取消" : "停止"}
                title={cancelling ? "正在取消" : "停止本轮"}
                aria-busy={cancelling}
                disabled={cancelling}
                className="send h-8 w-8 rounded-full"
                onClick={() => void cancelTurn()}
              >
                <Icon name="stop" size={17} />
              </button>
            ) : (
              <button
                type="button"
                data-testid="composer-send"
                aria-label="发送"
                title="发送"
                disabled={
                  replay.active ||
                  (value.trim() === "" && attachments.length === 0) ||
                  pending !== null
                }
                className="send h-8 w-8 rounded-full"
                onClick={() => void submit()}
              >
                <Icon name="arrow-up" size={17} />
              </button>
            )}
          </div>
        </div>

        {moreOpen && menu !== null ? (
          <Popover
            anchor={menu.anchor}
            placement="above"
            testId="composer-more-menu"
            onClose={() => setMenu(null)}
          >
            <div className="menu-label">
              <span>更多</span>
              <span className="menu-hint">输入区</span>
            </div>
            <button
              className="menu-item"
              type="button"
              role="menuitem"
              onClick={() => {
                setMenu(null);
                fileRef.current?.click();
              }}
            >
              <Icon name="folder" size={15} />
              <span className="grow">添加附件</span>
            </button>
            <button
              className="menu-item"
              type="button"
              role="menuitem"
              onClick={() => {
                setMenu(null);
                insertAtCursor("@");
              }}
            >
              <Icon name="source" size={15} />
              <span className="grow">引用工作区文件（@）</span>
            </button>
            <button
              className="menu-item"
              type="button"
              role="menuitem"
              onClick={() => {
                setMenu(null);
                insertAtCursor("/");
              }}
            >
              <Icon name="send" size={15} />
              <span className="grow">插入命令（/）</span>
            </button>
            <div className="menu-sep" />
            <button
              className="menu-item"
              type="button"
              role="menuitem"
              onClick={() => {
                setMenu(null);
                clearDraft();
                setAttachments([]);
              }}
            >
              <Icon name="close" size={15} />
              <span className="grow">清空草稿</span>
            </button>
          </Popover>
        ) : null}

        {workspaceOpen && menu !== null ? (
          <Popover
            anchor={menu.anchor}
            placement="above"
            testId="workspace-menu"
            onClose={() => setMenu(null)}
          >
            <div className="menu-label">
              <span>工作区</span>
              <span className="menu-hint">
                {currentSessionId === null ? "下一条消息" : "切换会新开会话"}
              </span>
            </div>
            <button
              role="menuitem"
              type="button"
              data-testid="workspace-option-ungrouped"
              data-active={selectedWorkspaceId === null}
              className={`menu-item${selectedWorkspaceId === null ? " selected" : ""}`}
              onClick={() => void pickWorkspace(null)}
            >
              <Icon name="folder" size={15} />
              <span className="grow">未分组</span>
              <span className="menu-detail">宿主默认目录</span>
              <span className="check">
                <Icon name="check" size={13} />
              </span>
            </button>
            {workspaces.map((item) => {
              const active =
                currentSessionId === null
                  ? selectedWorkspaceId === item.id
                  : sessionWorkspace?.id === item.id;
              const label = item.title.trim() || baseNameOf(item.path);
              return (
                <button
                  key={item.id}
                  role="menuitem"
                  type="button"
                  data-testid="workspace-option"
                  data-id={item.id}
                  data-active={active}
                  className={`menu-item${active ? " selected" : ""}`}
                  onClick={() => void pickWorkspace(item.id)}
                >
                  <Icon name="folder" size={15} />
                  <span className="grow">{label}</span>
                  <span className="menu-detail">{item.path}</span>
                  <span className="check">
                    <Icon name="check" size={13} />
                  </span>
                </button>
              );
            })}
            {picker === null ? null : (
              <>
                <div className="menu-sep" />
                <button
                  role="menuitem"
                  type="button"
                  data-testid="workspace-pick"
                  className="menu-item"
                  onClick={() => void pickWorkspaceDirectory()}
                >
                  <Icon name="folder-plus" size={15} />
                  <span className="grow">选择目录…</span>
                </button>
              </>
            )}
          </Popover>
        ) : null}

        {permissionOpen && menu !== null ? (
          <Popover
            anchor={menu.anchor}
            placement="above"
            testId="permission-menu"
            onClose={() => setMenu(null)}
          >
            <div className="menu-label">
              <span>沙箱与审批</span>
              <span className="menu-hint">本会话</span>
            </div>
            {PERMISSION_OPTIONS.map((option) => {
              const active = option.mode === permissionMode;
              const blocked = option.mode === "full" && !fullAllowed;
              return (
                <button
                  key={option.mode}
                  type="button"
                  role="menuitem"
                  data-testid="permission-option"
                  data-mode={option.mode}
                  data-active={active}
                  disabled={blocked}
                  title={blocked ? FULL_REASON : undefined}
                  className={`menu-item${active ? " selected" : ""}`}
                  onClick={() => void pickPermission(option.mode)}
                >
                  <Icon name={option.icon} size={15} />
                  <span className="grow">{PERMISSION_MODE_LABEL[option.mode]}</span>
                  {blocked ? <span className="menu-detail">默认关闭</span> : null}
                  <span className="check">
                    <Icon name="check" size={13} />
                  </span>
                </button>
              );
            })}
            {fullAllowed ? null : (
              <p data-testid="permission-full-reason" className="menu-note">
                {FULL_REASON}
              </p>
            )}
          </Popover>
        ) : null}

        {modelOpen && menu !== null ? (
          <Popover
            anchor={menu.anchor}
            placement="above"
            testId="model-menu"
            onClose={() => setMenu(null)}
          >
            <div className="menu-label">
              <span>模型服务</span>
              <span className="menu-hint">
                {hasModelOptions ? (shownModel?.provider ?? "默认") : "未配置"}
              </span>
            </div>
            {hasModelOptions ? null : (
              <div className="px-2 py-1 text-xs">
                <p data-testid="model-current" className="text-fg-secondary">
                  {modelLabel}
                </p>
                <p className="text-fg-muted">到设置里配置模型服务</p>
              </div>
            )}
            {options.map((option) => {
              // provider + model 相同还不够：同名模型在不同端点上不是同一个选择。
              const sameEndpoint =
                option.body.base_url === undefined ||
                option.body.base_url === (shownModel?.base_url ?? null);
              const active =
                shownModel !== null &&
                option.body.provider === shownModel.provider &&
                (option.body.model ?? null) === shownModel.model &&
                sameEndpoint;
              return (
                <button
                  key={option.key}
                  type="button"
                  data-testid="model-option"
                  data-key={option.key}
                  data-active={active}
                  className={`menu-item${active ? " selected" : ""}`}
                  onClick={() => pickModel(option)}
                >
                  <ProviderIcon name={option.iconName} preset={option.iconPreset} />
                  <span className="grow">{option.label}</span>
                  <span className="menu-detail">{option.detail}</span>
                  <span className="check">
                    <Icon name="check" size={13} />
                  </span>
                </button>
              );
            })}
            <div className="menu-sep" />
            {effortSupport.levels.length === 0 ? (
              <p data-testid="model-effort-unsupported" className="menu-note">
                这个模型没有可调的思考强度
              </p>
            ) : (
              <button
                type="button"
                data-testid="model-effort"
                data-effort={currentEffort ?? ""}
                aria-expanded={effortOpen}
                className="menu-item"
                onClick={() => setEffortOpen((open) => !open)}
              >
                <span className="grow">推理等级</span>
                <span className="menu-detail">{effortLabel(currentEffort)}</span>
                <Icon name="chevron" size={12} className={effortOpen ? "rotate-90" : ""} />
              </button>
            )}
            {effortOpen
              ? effortSupport.levels.map((level) => (
                  <button
                    key={level}
                    type="button"
                    role="menuitem"
                    data-testid="model-effort-option"
                    data-level={level}
                    data-active={level === currentEffort}
                    className={`menu-item${level === currentEffort ? " selected" : ""}`}
                    onClick={() => pickEffort(level)}
                  >
                    <span className="grow">{effortLabel(level)}</span>
                    <span className="check">
                      <Icon name="check" size={13} />
                    </span>
                  </button>
                ))
              : null}
            {modelNotice === null ? null : (
              <p data-testid="model-notice" className="menu-note">
                {modelNotice}
              </p>
            )}
            <div className="menu-sep" />
            <button
              type="button"
              data-testid="model-settings"
              className="menu-item"
              onClick={() => {
                setMenu(null);
                setSettingsOpen(true);
              }}
            >
              <span className="grow">进入模型设置</span>
            </button>
          </Popover>
        ) : null}
        <input
          ref={fileRef}
          data-testid="composer-file-input"
          type="file"
          multiple
          hidden
          onChange={(event) => {
            void addFiles(Array.from(event.target.files ?? []));
            event.target.value = "";
          }}
        />
      </div>

      {confirmOpen ? (
        <Dialog
          labelId="permission-confirm-title"
          testId="permission-confirm"
          onClose={() => setConfirmOpen(false)}
        >
          <h2 id="permission-confirm-title" className="text-sm font-medium text-fg">
            确认启用完全访问？
          </h2>
          <p className="mt-2 text-xs text-fg-secondary">
            完全访问会绕过工作区边界，并且改动不再逐次征求你的审批。只在你清楚风险时启用。
          </p>
          <label className="mt-3 flex items-start gap-2 text-xs text-fg-secondary">
            <input
              data-testid="permission-confirm-check"
              type="checkbox"
              checked={confirmChecked}
              onChange={(event) => setConfirmChecked(event.target.checked)}
              className="mt-0.5"
            />
            <span>我已了解这些风险，并愿意继续</span>
          </label>
          <div className="mt-3 flex justify-end gap-2">
            <button
              type="button"
              data-testid="permission-confirm-cancel"
              className="btn secondary sm"
              onClick={() => setConfirmOpen(false)}
            >
              取消
            </button>
            <button
              type="button"
              data-testid="permission-confirm-ok"
              disabled={!confirmChecked}
              className="btn primary sm"
              onClick={() => void confirmFullAccess()}
            >
              启用完全访问
            </button>
          </div>
        </Dialog>
      ) : null}

      <UsageBar
        records={usageRecords}
        sessionId={currentSessionId}
        foldedTurns={projection.foldedTurns}
      />
    </div>
  );
}
