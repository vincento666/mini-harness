/** 消息行尾部动作：复制正文与跳到事件；纯图标，反馈靠 CSS 动画复位。 */
import { useState } from "react";
import IconButton from "./IconButton";

interface MessageActionsProps {
  text: string;
  seq: number | null;
  onJump: (seq: number) => void;
}

export default function MessageActions({ text, seq, onJump }: MessageActionsProps) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    void Promise.resolve(navigator.clipboard?.writeText(text)).then(() => setCopied(true));
  };
  return (
    <div data-testid="message-actions" className="mt-1 flex items-center gap-1">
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
