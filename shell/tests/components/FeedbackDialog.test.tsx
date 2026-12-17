// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import FeedbackDialog from "../../src/components/FeedbackDialog";
import { getFeedbackConfig, sendFeedback } from "../../src/runtime/controller";

vi.mock("../../src/runtime/controller", () => ({
  getFeedbackConfig: vi.fn(),
  sendFeedback: vi.fn(),
}));

const configMock = vi.mocked(getFeedbackConfig);
const sendMock = vi.mocked(sendFeedback);

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

async function open(configured: boolean): Promise<void> {
  configMock.mockResolvedValue({ configured });
  render(<FeedbackDialog onClose={() => undefined} />);
  await waitFor(() => expect(screen.getByTestId("feedback-submit")).toBeInTheDocument());
}

describe("FeedbackDialog", () => {
  it("未配置时 token 必填且输入框是 password", async () => {
    await open(false);
    const token = screen.getByTestId("feedback-token");
    expect(token).toHaveAttribute("type", "password");
    expect(screen.getByTestId("feedback-token-label")).toHaveTextContent("必填");

    fireEvent.change(screen.getByTestId("feedback-body"), { target: { value: "正文" } });
    expect(screen.getByTestId("feedback-submit")).toBeDisabled();

    fireEvent.change(token, { target: { value: "github_pat_x" } });
    expect(screen.getByTestId("feedback-submit")).toBeEnabled();
  });

  it("已配置时显示可替换并允许留空提交", async () => {
    await open(true);
    expect(screen.getByTestId("feedback-token-label")).toHaveTextContent("已配置，可替换");
    expect(screen.getByTestId("feedback-token")).toHaveAttribute("placeholder", "已配置，可替换（留空沿用）");

    fireEvent.change(screen.getByTestId("feedback-body"), { target: { value: "正文" } });
    expect(screen.getByTestId("feedback-submit")).toBeEnabled();
  });

  it("提交后清空 token 并显示 issue 链接", async () => {
    await open(false);
    sendMock.mockResolvedValue({
      issue_url: "https://github.com/vincento666/mini-harness/issues/7",
      issue_number: 7,
      recorded: true,
    });
    fireEvent.change(screen.getByTestId("feedback-body"), { target: { value: "正文" } });
    fireEvent.change(screen.getByTestId("feedback-token"), { target: { value: "github_pat_x" } });
    fireEvent.submit(screen.getByTestId("feedback-dialog").querySelector("form")!);

    await waitFor(() => expect(screen.getByTestId("feedback-issue-link")).toBeInTheDocument());
    expect(sendMock).toHaveBeenCalledWith({ title: undefined, body: "正文", token: "github_pat_x", remember: false });
    expect(screen.getByTestId("feedback-issue-link")).toHaveAttribute(
      "href",
      "https://github.com/vincento666/mini-harness/issues/7",
    );
  });

  it("失败显示具体原因且不假装成功", async () => {
    await open(false);
    sendMock.mockRejectedValue(
      new Error("FEEDBACK_TOKEN_INVALID: 反馈 token 无效或缺少 issues: write 权限"),
    );
    fireEvent.change(screen.getByTestId("feedback-body"), { target: { value: "正文" } });
    fireEvent.change(screen.getByTestId("feedback-token"), { target: { value: "bad" } });
    fireEvent.submit(screen.getByTestId("feedback-dialog").querySelector("form")!);

    await waitFor(() =>
      expect(screen.getByTestId("feedback-error")).toHaveTextContent(
        "反馈 token 无效或缺少 issues: write 权限",
      ),
    );
    expect(screen.queryByTestId("feedback-issue-link")).toBeNull();
    expect(screen.getByTestId("feedback-token")).toHaveValue("");
    expect(screen.getByTestId("feedback-body")).toHaveValue("正文");
  });
});
