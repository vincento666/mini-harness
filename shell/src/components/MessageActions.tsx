/** 消息行尾部动作：时间 + 复制正文 + 跳到事件；纯图标，反馈靠 CSS 动画复位。 */
import { useState } from "react";
import { formatTokens } from "../core/metering";
import { stampTime } from "../core/time";
import IconButton from "./IconButton";

interface MessageActionsProps {
  text: string;
  seq: number | null;
  onJump: (seq: number) => void;
  /** 消息落盘时间：用户气泡下方的时间行；缺省或坏值不显示。 */
  time?: string | null;
  /** 该回合的总消耗（四桶合计）；没有 usage 时为 null，不显示。 */
  tokens?: number | null;
  /** 悬停说明：四桶拆分，让「总量含缓存」这件事不靠猜。 */
  tokensTitle?: string | null;
}

export default function MessageActions({
  text,
  seq,
  onJump,
  time = null,
  tokens = null,
  tokensTitle = null,
}: MessageActionsProps) {
  const [copied, setCopied] = useState(false);
  const stamp = time === null ? "" : stampTime(time);
  const copy = () => {
    void Promise.resolve(navigator.clipboard?.writeText(text)).then(() => setCopied(true));
  };
  return (
    <div data-testid="message-actions" className="message-actions">
      {stamp === "" ? null : (
        <time data-testid="message-time" dateTime={time ?? undefined} className="message-time">
          {stamp}
        </time>
      )}
      <IconButton
        dense
        testId="message-copy"
        label={copied ? "已复制" : "复制正文"}
        icon={copied ? "check" : "copy"}
        onClick={copy}
      />
      {seq === null ? null : (
        <IconButton
          dense
          testId="message-source"
          label="跳到事件"
          icon="source"
          onClick={() => onJump(seq)}
        />
      )}
      {tokens === null || tokens === undefined ? null : (
        <span
          data-testid="message-tokens"
          className="message-tokens"
          title={tokensTitle ?? "本回合 token 消耗（输入含缓存 + 输出）"}
        >
          {formatTokens(tokens)}
        </span>
      )}
      {copied ? (
        <span
          data-testid="copy-feedback"
          aria-hidden="true"
          className="copy-feedback"
          onAnimationEnd={() => setCopied(false)}
        />
      ) : null}
    </div>
  );
}
