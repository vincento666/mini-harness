import { useAppStore } from "../stores/app";
import Dialog from "./Dialog";
import IconButton from "./IconButton";
import ProviderForm from "./ProviderForm";

interface Props {
  onClose: () => void;
}

/** 首次启动的 provider 引导：预设只填 token、自定义填端点；token 只交给宿主。 */
export default function StartDialog({ onClose }: Props) {
  const phase = useAppStore((state) => state.phase);
  const submitToken = useAppStore((state) => state.submitToken);
  // 还没有宿主访问令牌时，同一张卡片里先立身份：不叠第二个窗口。
  const needsHostToken = phase === "no-token";

  async function acceptHostToken(token: string): Promise<boolean> {
    if (token === "") return false;
    await submitToken(token);
    return useAppStore.getState().phase !== "no-token";
  }

  return (
    <Dialog labelId="start-title" testId="start-dialog" onClose={onClose} showClose={false}>
      <div className="mb-3 flex items-start justify-between gap-2">
        <div className="space-y-1">
          <h2 id="start-title" className="text-sm font-medium text-fg">
            连接模型服务
          </h2>
          <p className="text-xs text-fg-muted">
            保存为默认 provider / model；之后可在设置里修改。会话 ID 由宿主生成，这里不需要填。
          </p>
        </div>
        <IconButton
          label="关闭"
          icon="close"
          dense
          onClick={onClose}
          testId="start-close"
          className="rounded-lg focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-fg-muted"
        />
      </div>

      <ProviderForm
        submitLabel="保存并开始"
        onHostToken={needsHostToken ? acceptHostToken : undefined}
        onDone={onClose}
      />
      <div className="mt-2">
        <button
          data-testid="start-skip"
          type="button"
          className="text-sm text-fg-secondary"
          onClick={onClose}
        >
          稍后
        </button>
      </div>
    </Dialog>
  );
}
