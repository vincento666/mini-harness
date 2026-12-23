"""seam ⑥ 共用的 CLI 黑盒 helper：真实子进程调用，且子进程的执行也计入覆盖率。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from paths import PYPROJECT_TOML, REPO_ROOT

__all__ = [
    "_FakeEndpoint",
    "_LiveStreams",
    "_cli",
    "_cli_console_process",
    "_cli_process",
    "_probe2_fired",
    "_probe_fallback_broadcast",
    "_probe_fresh_console",
    "_probe_group_target",
    "_probe_ignore_inherited",
    "_probe_late_sentinel",
    "_probe_say",
    "_send_ctrl_c",
]

# Windows 的控制台常量：`CREATE_NEW_CONSOLE` 是 `subprocess` 的同名值。
CREATE_NEW_CONSOLE = 0x00000010
CREATE_NEW_PROCESS_GROUP = 0x00000200


class _FakeEndpoint:
    """一个只监听 127.0.0.1 的 chat completions 端点：记下收到的请求，回放固定响应。

    seam ⑥ 要判「真实适配器撞上真实 HTTP 状态」时用它：子进程走真的 httpx，server 在
    测试进程里监听 loopback 的一个随机端口——判据不依赖任何真端点、不需要密钥。
    """

    def __init__(self, *, status: int, body: dict[str, Any]) -> None:
        self.requests: list[dict[str, Any]] = []
        endpoint = self

        class _Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("content-length", "0"))
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                endpoint.requests.append(
                    {
                        "path": self.path,
                        "authorization": self.headers.get("authorization"),
                        "body": payload,
                    }
                )
                encoded = json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def log_message(self, *args: Any) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> _FakeEndpoint:
        self._thread.start()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._server.shutdown()
        self._server.server_close()

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}/v1"


# 接受 `--workspace` 的子命令；其余子命令（replay/usage/goal）不能带这个 flag。
_WORKSPACE_COMMANDS = frozenset({"run", "serve", "host", "chat"})

# 「没指定」的哨兵：默认注入 cwd（逐点同旧），`None` 是显式不注入（默认工作区判据用）。
_CWD = object()


def _target(cwd: Path, workspace: Path | object | None) -> Path | None:
    """哨兵 → 具体路径：默认注入调用方给的 cwd，`None` 是不注入。"""
    return cwd if workspace is _CWD else workspace  # type: ignore[return-value]


def _command(*args: str, workspace: Path | None = None) -> list[str]:
    """命令前缀 + 参数；带 `--workspace` 的子命令在给了 `workspace` 时注入它。

    默认模式下工作区不再等于 cwd（default-session-workspace），所以黑盒统一把旧的默认值
    显式写出来——逐测试不用改。要测默认模式的用例传 `workspace=None` 关掉注入。
    """
    extra: list[str] = []
    if (
        workspace is not None
        and args
        and args[0] in _WORKSPACE_COMMANDS
        and "--workspace" not in args
    ):
        extra = ["--workspace", str(workspace)]
    return [
        sys.executable,
        "-m",
        "coverage",
        "run",
        "--rcfile",
        str(PYPROJECT_TOML),
        "-p",
        "-m",
        "mini_harness.cli.main",
        *args,
        *extra,
    ]


def _child_env(env: dict[str, str] | None, home: Path) -> dict[str, str]:
    """子进程的环境：外层环境打底，调用方给的变量覆盖上去。

    不能拿 `env` 直接当子进程的全部环境：Windows 上缺 `SystemRoot` / `windir` 时 winsock 初始化
    失败，`import asyncio` 当场炸在 `_overlapped` 上（`OSError: [WinError 10106]`）。`env` 的语义
    一直是「追加几个变量」（token、`MINIHNS_HOME`），不是「换掉整个环境」。
    """
    child_env = {**os.environ, **(env or {})}
    # 用户目录落到测试自己的临时目录：默认工作区/技能根/契约都不碰真实家目录。
    child_env.setdefault("MINIHNS_HOME", str(home))
    # 外层可以用 `COVERAGE_FILE=<dir>/.coverage` 把一次运行的所有 partial 收在同一个目录里，
    # 这样 `coverage combine` 只合并本次的数据，不会把仓库根的历史 partial 一起算进来。
    child_env["COVERAGE_FILE"] = os.environ.get("COVERAGE_FILE", str(REPO_ROOT / ".coverage"))
    return child_env


def _cli(
    *args: str,
    cwd: Path,
    env: dict[str, str] | None = None,
    stdin_text: str | None = None,
    workspace: Path | object | None = _CWD,
) -> subprocess.CompletedProcess[str]:
    """跑一次 `python -m mini_harness.cli.main`，返回 CompletedProcess（UTF-8 文本）。

    子进程自己套一层 `coverage run`，这样 seam ⑥ 的黑盒调用也记账。两个坑都在这儿解决：
    测试的 `cwd` 是 tmp_path（在仓库外），coverage 找不到配置文件，所以显式 `--rcfile` 指回
    仓库根的 pyproject.toml；partial 数据文件默认落在 cwd，`coverage combine` 扫不到，所以
    用 `COVERAGE_FILE` 把它写进仓库根，配合 `-p` 让每个子进程各写一份 `.coverage.<pid>`。

    `stdin_text` 只给一条判据用：把 stdin 换成**管道**（仍然不是 tty），看门会不会把喂进来的
    `y` 当成人的回答。默认那条路径固定成「非 tty 且立刻 EOF」，黑盒因此拿到确定的 UNAVAILABLE，
    不看运行环境脸色。
    """
    return subprocess.run(
        _command(*args, workspace=_target(cwd, workspace)),
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=_child_env(env, cwd / ".minihns-home"),
        stdin=None if stdin_text is not None else subprocess.DEVNULL,
        input=stdin_text,
    )


def _cli_process(
    *args: str,
    cwd: Path,
    keep_stdin_open: bool = False,
    env: dict[str, str] | None = None,
    creationflags: int = 0,
    workspace: Path | object | None = _CWD,
) -> subprocess.Popen[str]:
    """同一条命令，但以 `Popen` 起：用来在 session 进行中给它发信号。

    `keep_stdin_open` 给 `chat` 用：REPL 的 stdin 是一根一直开着的管道，测试往里写行、写完再关。
    默认那条路径仍是「非 tty 且立刻 EOF」。`env` 给 host 用：token 只走环境变量。
    `creationflags` 给 host 用：Windows 上要 `CREATE_NEW_PROCESS_GROUP` 才能发 Ctrl-Break。
    """
    return subprocess.Popen(
        _command(*args, workspace=_target(cwd, workspace)),
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        env=_child_env(env, cwd / ".minihns-home"),
        stdin=subprocess.PIPE if keep_stdin_open else subprocess.DEVNULL,
        creationflags=creationflags,
    )


# 中转进程：它自己拥有一张真实控制台（由调用方用 `CREATE_NEW_CONSOLE` 起），把 CLI 跑成它的
# 子进程；收到哨兵文件就往**那张控制台的输入缓冲区**注入一对 Ctrl-C 键记录，让 conhost 按
# 「用户按下 Ctrl-C」的正常路径把 CTRL_C_EVENT 送给该控制台上的进程组。它先用
# `SetConsoleCtrlHandler(NULL, TRUE)` 把自己摘出去，所以每次投递只打到 CLI 那棵树。
#
# 为什么不让 pytest 自己投：`GenerateConsoleCtrlEvent` 不能把 CTRL_C_EVENT 定向到进程组
# （文档：组号非零时函数成功、组内收不到），只能接上目标控制台按组号 0 广播；而接上去的进程
# 自己也会被打到，`SetConsoleCtrlHandler(NULL, TRUE)` 压不住 Python 自己的 SIGINT 处理器——
# pytest 正在用它，实测直接以 130 死掉（run 50448114229）。
#
# 为什么前两种投递都放弃：一次性 helper 外挂 `AttachConsole` 再广播（run 50452859968）与
# 「控制台拥有者自己广播」（#838）都没把信号送进 CLI 那棵树——chat 那条的 turn 1 两次都是靠
# bash 的 30 秒超时走完，serve 那条两次都是 `communicate` 超时。注入输入记录走 conhost 的按键
# 翻译路径，不依赖广播的组语义；CLI 从出生起就和投递者共享那张控制台。
_CTRL_C_WRAPPER = """
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import tempfile
import time

GENERIC_READ_WRITE = 0xC0000000
FILE_SHARE_ALL = 0x7
OPEN_EXISTING = 3
KEY_EVENT = 0x0001
VK_C = 0x43
VK_C_SCAN = 0x2E
LEFT_CTRL_PRESSED = 0x0008
INVALID_HANDLE = wt.HANDLE(-1).value


class _Char(ctypes.Union):
    _fields_ = [("UnicodeChar", wt.WCHAR), ("AsciiChar", wt.CHAR)]


class _KeyEvent(ctypes.Structure):
    _fields_ = [
        ("bKeyDown", wt.BOOL),
        ("wRepeatCount", wt.WORD),
        ("wVirtualKeyCode", wt.WORD),
        ("wVirtualScanCode", wt.WORD),
        ("uChar", _Char),
        ("dwControlKeyState", wt.DWORD),
    ]


class _Event(ctypes.Union):
    _fields_ = [("KeyEvent", _KeyEvent)]


class _InputRecord(ctypes.Structure):
    _fields_ = [("EventType", wt.WORD), ("Event", _Event)]


def _ctrl_c_records():
    records = (_InputRecord * 2)()
    for index, down in enumerate((True, False)):
        records[index].EventType = KEY_EVENT
        key = records[index].Event.KeyEvent
        key.bKeyDown = down
        key.wRepeatCount = 1
        key.wVirtualKeyCode = VK_C
        key.wVirtualScanCode = VK_C_SCAN
        key.uChar.UnicodeChar = "\\x03"
        key.dwControlKeyState = LEFT_CTRL_PRESSED
    return records


kernel32 = ctypes.windll.kernel32
create = kernel32.CreateFileW
create.restype = wt.HANDLE
create.argtypes = [
    wt.LPCWSTR,
    wt.DWORD,
    wt.DWORD,
    wt.LPVOID,
    wt.DWORD,
    wt.DWORD,
    wt.HANDLE,
]
write = kernel32.WriteConsoleInputW
write.argtypes = [
    wt.HANDLE,
    ctypes.POINTER(_InputRecord),
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
]
# 探针 7（只在本分支、只在 env 打开时）：换成 Python 级处理器——它不设「整进程忽略
# Ctrl-C」这个会被子进程继承的属性。默认路径逐字节不变。
if os.environ.get("MINIHNS_PROBE_NO_INHERIT_IGNORE"):
    import signal

    signal.signal(signal.SIGINT, lambda *args: None)
    print("[probe7] wrapper: python-level SIGINT handler, no inherited ignore", file=sys.stderr)
else:
    kernel32.SetConsoleCtrlHandler(None, True)

console_input = create("CONIN$", GENERIC_READ_WRITE, FILE_SHARE_ALL, None, OPEN_EXISTING, 0, None)
if console_input == INVALID_HANDLE:
    print("[ctrl-c] 打不开 CONIN$：注入通道不可用", file=sys.stderr, flush=True)

sentinel = os.path.join(tempfile.gettempdir(), f"minihns-ctrl-c-{os.getpid()}.flag")
# 继承来的 ignore 位必须显式清掉，否则子进程收不到 Ctrl-C：上面那句
# `SetConsoleCtrlHandler(None, True)` 设的属性随 CreateProcess 一路继承（MSDN：这条
# 属性由子进程继承），于是 CLI 出生就是聋的。依据 probe4 / probe8 的对照——同一张
# runner 新建的控制台，接收端清掉这一位就收得到，不清就永远收不到，唯一差别就是这一位。
# spawn 完再把中转进程自己摘回去：它不该被自己投的那一发打死。
kernel32.SetConsoleCtrlHandler(None, False)
child = subprocess.Popen(sys.argv[1:], stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr)
if not os.environ.get("MINHNS_PROBE_NO_INHERIT_IGNORE"):
    kernel32.SetConsoleCtrlHandler(None, True)
while child.poll() is None:
    if os.path.exists(sentinel):
        os.remove(sentinel)
        written = wt.DWORD(0)
        if not write(console_input, _ctrl_c_records(), 2, ctypes.byref(written)):
            print("[ctrl-c] WriteConsoleInputW 失败", file=sys.stderr, flush=True)
    time.sleep(0.02)
sys.exit(child.returncode)
"""


def _ctrl_c_sentinel(pid: int) -> Path:
    """投递口：中转进程按自己的 pid 推同一个路径，pytest 写文件就等于按一次 Ctrl-C。"""
    return Path(tempfile.gettempdir()) / f"minihns-ctrl-c-{pid}.flag"


def _cli_console_process(
    *args: str, cwd: Path, keep_stdin_open: bool = False
) -> subprocess.Popen[str]:
    """Windows 的 Ctrl-C 黑盒：子进程跑在一张独立控制台的中转进程下面。

    不给 `CREATE_NEW_PROCESS_GROUP`：文档写明带这个 flag 起的进程组里 Ctrl-C 默认关闭
    （`CreateProcessW` 的 creation flags 一节）。独立控制台就够隔离了——那上面只有中转进程与
    CLI 那棵树（见 `_CTRL_C_WRAPPER`）。std 三条句柄照旧是管道（中转进程原样透传），所以 tty
    检测与别的黑盒一致；`Popen` 的 pid 是中转进程，`returncode` 也是 CLI 的退出码。
    """
    return subprocess.Popen(
        [sys.executable, "-c", _CTRL_C_WRAPPER, *_command(*args, workspace=_target(cwd, _CWD))],
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        env=_child_env(None, cwd / ".minihns-home"),
        stdin=subprocess.PIPE if keep_stdin_open else subprocess.DEVNULL,
        creationflags=CREATE_NEW_CONSOLE,
    )


def _send_ctrl_c(pid: int) -> None:
    """请那个中转进程在它那张控制台上投一次 Ctrl-C。

    写哨兵文件而不是自己调 `GenerateConsoleCtrlEvent`：投递者必须是控制台的拥有者，见
    `_CTRL_C_WRAPPER`。每次写完文件中转进程都会删掉再投一次，所以连着调用就是连着投；
    中转进程已经退出时什么也不会发生。

    probe/win-ctrl-c：每个 pid 第一次投递前先打一遍探针 3 的控制台读数（见下方探针段）。
    读数与投递是两件事，探针只读、不改投递路径。
    """
    if sys.platform == "win32" and pid not in _PROBED_PIDS:
        _PROBED_PIDS.add(pid)
        _probe_console_apis(pid)
    _ctrl_c_sentinel(pid).touch()


# ---------------------------------------------------------------------------
# 探针（只属于 probe/win-ctrl-c 分支；只读、不改任何判据）
#
# 要分开的两件事：
#   C1 事件没进那张控制台 —— 投递目标不对，或 CI 里根本没有可接的控制台；
#   C2 整棵树带着「忽略 Ctrl-C」属性 —— wrapper 的 `SetConsoleCtrlHandler(None, True)`
#      被子进程继承（MSDN：这条属性随 CreateProcess 继承），事件进了控制台也不响。
#
# 三个读数各管一段：
#   探针 1（test_cli_chat 的挂起脚本）：挂起脚本自己写 `start` / `sigint`，
#           是「事件有没有打进这张控制台里的进程组」的唯一直接证据；
#   探针 2（`_chat_sigint_handler` 的 env 门控行）：CLI 的 Python 层有没有收到 SIGINT；
#   探针 3（下面这一段）：pytest 自己的控制台进程表、attach 目标控制台的返回值、
#           以及「接上目标控制台后按组广播」这条回退路径的返回值。
#
# 不把 `AttachConsole` 直接做在 pytest 进程里：一个进程只能挂一张控制台，接上去就再也
# 回不到 runner 那张，后续读数全失真。改成一次性子进程去做，读数照原样打回来。
# ---------------------------------------------------------------------------

_PROBE_ATTACH_SCRIPT = r"""
import ctypes
import ctypes.wintypes as wt
import signal
import sys
import time

k32 = ctypes.windll.kernel32
k32.AttachConsole.argtypes = [wt.DWORD]
k32.AttachConsole.restype = wt.BOOL
k32.FreeConsole.restype = wt.BOOL
k32.GetConsoleProcessList.argtypes = [ctypes.POINTER(wt.DWORD), wt.DWORD]
k32.GetConsoleProcessList.restype = wt.DWORD
k32.GenerateConsoleCtrlEvent.argtypes = [wt.DWORD, wt.DWORD]
k32.GenerateConsoleCtrlEvent.restype = wt.BOOL
k32.SetConsoleCtrlHandler.argtypes = [wt.LPVOID, wt.BOOL]

CTRL_C_EVENT = 0
mode = sys.argv[1]
target = int(sys.argv[2])


def say(text):
    print(text, flush=True)


def _on_ctrl_c(signum, frame):
    say("got-ctrl-c signum=%d" % signum)
    sys.exit(0)


def attach():
    k32.FreeConsole()
    ok = k32.AttachConsole(target)
    err = k32.GetLastError()
    say("attach_rc=%d attach_err=%d" % (int(ok), err))
    if not ok:
        return False
    buf = (wt.DWORD * 64)()
    count = k32.GetConsoleProcessList(buf, 64)
    pids = [int(buf[i]) for i in range(min(int(count), 64))]
    say("gcp_count=%d gcp_pids=%s" % (int(count), pids))
    return True


if mode == "attach":
    attached = attach()
    sys.exit(0 if attached else 3)

if mode == "broadcast":
    if not attach():
        sys.exit(3)
    # 先把自己摘出去：不然这一发会先打死投递者，读数就丢了。
    k32.SetConsoleCtrlHandler(None, True)
    time.sleep(0.05)
    rc = k32.GenerateConsoleCtrlEvent(CTRL_C_EVENT, 0)
    say("generate_rc=%d generate_err=%d" % (int(rc), k32.GetLastError()))
    sys.exit(0)

if mode == "broadcast-group":
    # `#183` 回退到的那条路：接上目标控制台，按**组号**发（dwProcessGroupId != 0）。
    if not attach():
        sys.exit(3)
    k32.SetConsoleCtrlHandler(None, True)
    time.sleep(0.05)
    rc = k32.GenerateConsoleCtrlEvent(CTRL_C_EVENT, target)
    say("generate_group=%d generate_rc=%d generate_err=%d" % (target, int(rc), k32.GetLastError()))
    sys.exit(0)

if mode in ("sentinel", "console-child", "console-child-ignore"):
    # 接收端：只有 sentinel 需要 attach（console-child 用的是调用方 CREATE_NEW_CONSOLE 新建的
    # 那一张，出生即挂上）。先显式装好处理器再说 `ready`——解释器启动期间装没装好是时序问题，
    # 不能让它把读数搅浑。`SetConsoleCtrlHandler(None, False)` 把 CREATE_NEW_PROCESS_GROUP
    # 默认打开的「忽略 Ctrl+C」显式还回来，否则接收端先天聋，读数就成了假阴性。
    if mode == "sentinel" and not attach():
        sys.exit(3)
    if mode != "console-child-ignore":
        k32.SetConsoleCtrlHandler(None, False)
    signal.signal(signal.SIGINT, _on_ctrl_c)
    say("ready")
    while True:
        time.sleep(0.05)
"""

_PROBED_PIDS: set[int] = set()


def _probe_say(text: str) -> None:
    """探针输出一律 ASCII：Windows runner 的 stdout 是 cp1252，一个全角标点就当场
    `UnicodeEncodeError`，读数还没打出来测试就先红了。"""
    print(text, flush=True)


def _probe_helper(mode: str, pid: int) -> str:
    """跑一次性子进程做 attach / broadcast，把它的原始读数原样带回来。"""
    done = subprocess.run(
        [sys.executable, "-c", _PROBE_ATTACH_SCRIPT, mode, str(pid)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )
    return f"{done.stdout or ''}{done.stderr or ''}"


def _probe_console_apis(pid: int) -> None:
    """探针 3：pytest 自己那张控制台的进程表 + attach 目标控制台的读数。"""
    import ctypes
    import ctypes.wintypes as wt

    kernel32 = ctypes.windll.kernel32
    kernel32.GetConsoleProcessList.argtypes = [ctypes.POINTER(wt.DWORD), wt.DWORD]
    kernel32.GetConsoleProcessList.restype = wt.DWORD
    buf = (wt.DWORD * 64)()
    count = int(kernel32.GetConsoleProcessList(buf, 64))
    pids = [int(buf[i]) for i in range(min(count, 64))]
    _probe_say(f"[probe3] gcp_self count={count} pids={pids} (0 = runner has no console)")
    for line in _probe_helper("attach", pid).splitlines():
        _probe_say(f"[probe3] attach target={pid} {line}")


def _probe_pump(prefix: str, process: subprocess.Popen[str]) -> None:
    """把接收端的每一行即时打出来：日志里的先后顺序就是读数的一部分。"""

    def run() -> None:
        stream = process.stdout
        if stream is None:
            return
        for line in stream:
            _probe_say(f"{prefix} {line.rstrip()}")

    threading.Thread(target=run, daemon=True).start()


def _probe_stop(process: subprocess.Popen[str]) -> None:
    process.terminate()
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=15)


def _probe_fallback_broadcast(pid: int) -> None:
    """探针 3b：接上目标控制台按组广播一次，看它到底送不送得到。

    只在注入路径没留下任何痕迹时调用，两种读数的因果因此不混。sentinel 不设 ignore：
    sentinel 收到而 CLI 不响 → C2；sentinel 也不响 → C1。
    """
    if sys.platform != "win32":
        _probe_say("[probe3] fallback skipped: not win32")
        return
    sentinel = subprocess.Popen(
        [sys.executable, "-c", _PROBE_ATTACH_SCRIPT, "sentinel", str(pid)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )
    _probe_pump("[probe3] sentinel", sentinel)
    # 6 秒是给解释器启动留的余量（这台 runner 上 Python 起步实测约 2 秒）：接收端先装处理器
    # 再报 `ready`，发送时它必须已经在等，否则「没收到」会被时序冒充。
    time.sleep(6.0)
    for line in _probe_helper("broadcast", pid).splitlines():
        _probe_say(f"[probe3] broadcast {line}")
    time.sleep(3.0)
    _probe_stop(sentinel)


def _probe2_fired(stderr: str) -> bool:
    return "[probe2] chat sigint handler fired" in stderr


def _probe_fresh_console() -> None:
    """探针 4（对照组）：runner 上新建一张控制台、往那张控制台广播，接得到接不到。

    探针 3b 说的是「这张控制台」的读数；这一条把控制台换成刚由 runner 自己创建的，
    用来分开「中转进程那张控制台有问题」与「这台 runner 的会话根本收不到控制台事件」。
    """
    if sys.platform != "win32":
        _probe_say("[probe4] skipped: not win32")
        return
    child = subprocess.Popen(
        [sys.executable, "-c", _PROBE_ATTACH_SCRIPT, "console-child", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        creationflags=CREATE_NEW_CONSOLE,
    )
    _probe_pump("[probe4] child", child)
    time.sleep(6.0)
    for line in _probe_helper("broadcast", child.pid).splitlines():
        _probe_say(f"[probe4] broadcast {line}")
    time.sleep(3.0)
    _probe_stop(child)


def _probe_group_target() -> None:
    """探针 5：复刻 `#183` 回退到的那条路——目标自带控制台与进程组，按组号发 CTRL_C_EVENT。

    探针 4 用的是组号 0（广播）。`#183` 的 helper 用的是组号非零，两个形式在 conhost 里
    不一定等价，所以这一条要单独测：它通不通，直接决定 #183 那条修法有没有效。
    """
    if sys.platform != "win32":
        _probe_say("[probe5] skipped: not win32")
        return
    child = subprocess.Popen(
        [sys.executable, "-c", _PROBE_ATTACH_SCRIPT, "console-child", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        creationflags=CREATE_NEW_CONSOLE | CREATE_NEW_PROCESS_GROUP,
    )
    _probe_pump("[probe5] child", child)
    time.sleep(6.0)
    for line in _probe_helper("broadcast-group", child.pid).splitlines():
        _probe_say(f"[probe5] broadcast-group {line}")
    time.sleep(3.0)
    _probe_stop(child)


def _probe_late_sentinel() -> None:
    """探针 6：把「晚接上一张控制台」与「那张控制台本身」分开。

    新控制台由 runner 现建（探针 4 已证它能投递），接收端两个都在场：
      甲 出生就在这张控制台上（console-child）；
      乙 出生在别处、事后 FreeConsole + AttachConsole 接上来（sentinel）。
    两个都 ready 之后往这张控制台广播一次：
      甲收到、乙没收到 → 差别在「晚接上」这一维，控制台本身没问题；
      两个都没收到     → 差别在这张控制台。
    """
    if sys.platform != "win32":
        _probe_say("[probe6] skipped: not win32")
        return
    child = subprocess.Popen(
        [sys.executable, "-c", _PROBE_ATTACH_SCRIPT, "console-child", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        creationflags=CREATE_NEW_CONSOLE,
    )
    _probe_pump("[probe6] child", child)
    # 先等甲起来：乙要用甲的 pid 去 attach 那张控制台。
    time.sleep(5.0)
    sentinel = subprocess.Popen(
        [sys.executable, "-c", _PROBE_ATTACH_SCRIPT, "sentinel", str(child.pid)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )
    _probe_pump("[probe6] sentinel", sentinel)
    time.sleep(6.0)
    for line in _probe_helper("broadcast", child.pid).splitlines():
        _probe_say(f"[probe6] broadcast {line}")
    time.sleep(3.0)
    _probe_stop(sentinel)
    _probe_stop(child)


def _probe_ignore_inherited() -> None:
    """探针 8：接收端**不**清 ignore 位，看它在这台 runner 上还接不接得到。

    探针 4/5/6 的接收端都显式调了 `SetConsoleCtrlHandler(None, False)`。这一条把那一步
    拿掉：如果它接不到，就说明「忽略 Ctrl-C」这个属性是 runner 的进程链一路带下来的，
    默认就有——产品侧没有任何地方去清它，于是 CLI 从出生起就是聋的。
    """
    if sys.platform != "win32":
        _probe_say("[probe8] skipped: not win32")
        return
    child = subprocess.Popen(
        [sys.executable, "-c", _PROBE_ATTACH_SCRIPT, "console-child-ignore", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        creationflags=CREATE_NEW_CONSOLE,
    )
    _probe_pump("[probe8] child", child)
    time.sleep(6.0)
    for line in _probe_helper("broadcast", child.pid).splitlines():
        _probe_say(f"[probe8] broadcast {line}")
    time.sleep(3.0)
    _probe_stop(child)


class _LiveStreams:
    """把子进程的 stdout / stderr 实时读进内存：判据能在会话进行中看到已经打出来的东西。

    逐字符读，不按行：提示符不带换行之后，按行读要等到下一条带换行的输出才看得见它。
    """

    def __init__(self, process: subprocess.Popen[str]) -> None:
        self._process = process
        self._out: list[str] = []
        self._err: list[str] = []
        self._lock = threading.Lock()
        self._threads = [
            threading.Thread(target=self._pump, args=(stream, sink), daemon=True)
            for stream, sink in ((process.stdout, self._out), (process.stderr, self._err))
        ]

    @staticmethod
    def _pump(stream: Any, sink: list[str]) -> None:
        if stream is None:
            return
        while True:
            char = stream.read(1)
            if not char:
                return
            sink.append(char)

    def start(self) -> _LiveStreams:
        for thread in self._threads:
            thread.start()
        return self

    def stdout(self) -> str:
        with self._lock:
            return "".join(self._out)

    def stderr(self) -> str:
        with self._lock:
            return "".join(self._err)

    def wait_for_stdout(self, needle: str, reason: str, timeout: float = 25.0) -> None:
        """等到 stdout 上出现那串字符；等不到就是「屏幕上还没到那一刻」，判据当场失败。"""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if needle in self.stdout():
                return
            if self._process.poll() is not None:
                break
            time.sleep(0.05)
        self._process.kill()
        pytest.fail(f"子进程的 stdout 上没出现 {needle!r}（{reason}）：实得 {self.stdout()!r}")

    def finish(self, timeout: float = 40.0) -> tuple[int, str, str]:
        """等子进程退出、把两条流收全，返回 (退出码, stdout, stderr)。"""
        try:
            returncode = self._process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self._process.kill()
            raise
        for thread in self._threads:
            thread.join(timeout=10)
        return returncode, self.stdout(), self.stderr()
