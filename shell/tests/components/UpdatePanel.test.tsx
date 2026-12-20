// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import UpdatePanel from "../../src/components/UpdatePanel";
import type { UpdaterBridge, UpdaterState } from "../../src/runtime/updater";

function state(overrides: Partial<UpdaterState> = {}): UpdaterState {
  return {
    phase: "idle",
    currentVersion: "0.1.0",
    version: null,
    percent: 0,
    transferred: 0,
    total: 0,
    message: null,
    canCheck: true,
    canInstall: false,
    unsupportedReason: null,
    manual: false,
    filePath: null,
    ...overrides,
  };
}

function installBridge(initial: UpdaterState, overrides: Partial<UpdaterBridge> = {}) {
  let listener: ((next: UpdaterState) => void) | null = null;
  const bridge: UpdaterBridge = {
    state: vi.fn(async () => initial),
    check: vi.fn(async () => initial),
    download: vi.fn(async () => true),
    install: vi.fn(async () => true),
    subscribe: vi.fn((fn) => {
      listener = fn;
      fn(initial);
      return () => {
        listener = null;
      };
    }),
    ...overrides,
  };
  (window as unknown as { minihnsUpdater?: UpdaterBridge }).minihnsUpdater = bridge;
  return {
    bridge,
    emit: (next: UpdaterState) => listener?.(next),
  };
}

afterEach(() => {
  cleanup();
  delete (window as unknown as { minihnsUpdater?: UpdaterBridge }).minihnsUpdater;
});

describe("UpdatePanel", () => {
  it("浏览器里没有更新桥时整块隐藏", () => {
    const { container } = render(<UpdatePanel />);
    expect(container.firstChild).toBeNull();
  });

  it("显示当前版本与「已是最新版本」", async () => {
    installBridge(state({ phase: "up-to-date", message: "已是最新版本" }));
    render(<UpdatePanel />);
    expect(await screen.findByTestId("updater-version")).toHaveTextContent("当前版本 0.1.0");
    expect(screen.getByTestId("updater-status")).toHaveTextContent("已是最新版本");
    expect(screen.queryByTestId("updater-install")).toBeNull();
  });

  it("发现新版本时只给「下载更新」，不会自动下载", async () => {
    const { bridge } = installBridge(state({ phase: "available", version: "0.1.1", message: "发现新版本 0.1.1" }));
    render(<UpdatePanel />);
    expect(await screen.findByTestId("updater-status")).toHaveTextContent("发现新版本 0.1.1");
    // autoDownload=false：下载必须由用户点。
    expect(bridge.download).not.toHaveBeenCalled();
    expect(screen.queryByTestId("updater-install")).toBeNull();
    fireEvent.click(screen.getByTestId("updater-download-update"));
    await waitFor(() => expect(bridge.download).toHaveBeenCalledTimes(1));
  });

  it("下载中显示百分比与进度条", async () => {
    const { emit } = installBridge(state({ phase: "available", version: "0.1.1" }));
    render(<UpdatePanel />);
    await screen.findByTestId("updater-version");
    emit(state({ phase: "downloading", version: "0.1.1", percent: 55, transferred: 55 * 1024, total: 100 * 1024 }));
    expect(await screen.findByTestId("updater-status")).toHaveTextContent("正在下载 55%");
    expect(screen.getByTestId("updater-progress")).toHaveProperty("value", 55);
  });

  it("校验失败显示红色原因且不出现安装按钮", async () => {
    const { emit } = installBridge(state());
    render(<UpdatePanel />);
    await screen.findByTestId("updater-version");
    emit(state({ phase: "error", message: "更新包校验失败，已放弃安装", canCheck: true }));
    const status = await screen.findByTestId("updater-status");
    expect(status).toHaveTextContent("更新包校验失败，已放弃安装");
    expect(status.className).toContain("text-red-400");
    expect(screen.queryByTestId("updater-install")).toBeNull();
  });

  it("下载完成后点「重启并安装」调用一次 install", async () => {
    const { bridge } = installBridge(
      state({
        phase: "downloaded",
        version: "0.1.1",
        message: "新版本 0.1.1 已下载，重启后安装",
        canInstall: true,
        canCheck: false,
      }),
    );
    render(<UpdatePanel />);
    const button = await screen.findByTestId("updater-install");
    fireEvent.click(button);
    await waitFor(() => expect(bridge.install).toHaveBeenCalledTimes(1));
  });

  it("点「检查更新」调用 check；不支持时给手动下载入口", async () => {
    const { bridge } = installBridge(state({ phase: "up-to-date" }));
    render(<UpdatePanel />);
    fireEvent.click(await screen.findByTestId("updater-check"));
    await waitFor(() => expect(bridge.check).toHaveBeenCalledTimes(1));
  });

  it("macOS 降级通道：按钮是「打开安装包」，提示手动覆盖与隐私与安全性放行", async () => {
    installBridge(
      state({
        phase: "downloaded",
        version: "0.1.1",
        message: "新版本 0.1.1 已下载，打开安装包后手动覆盖安装",
        canInstall: true,
        canCheck: false,
        manual: true,
        filePath: "/Users/u/Downloads/mini-harness-updates/0.1.1-mini-harness-0.1.1-mac-arm64.dmg",
      }),
    );
    render(<UpdatePanel />);
    expect(await screen.findByTestId("updater-install")).toHaveTextContent("打开安装包");
    expect(screen.getByText(/隐私与安全性/)).toBeInTheDocument();
  });

  it("portable / deb 显示不支持文案与下载链接，检查按钮禁用", async () => {
    installBridge(
      state({
        phase: "unsupported",
        message: "当前版本（便携版）不支持自动更新，请手动下载",
        canCheck: false,
        unsupportedReason: "portable",
      }),
    );
    render(<UpdatePanel />);
    expect(await screen.findByTestId("updater-status")).toHaveTextContent("不支持自动更新");
    expect(screen.getByTestId("updater-manual-download")).toHaveAttribute(
      "href",
      "https://github.com/vincento666/mini-harness/releases",
    );
    expect(screen.getByTestId("updater-check")).toBeDisabled();
  });
});
