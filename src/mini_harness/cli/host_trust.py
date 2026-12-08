"""host 的传输信任判定：绑定地址、Host/Origin 栅栏、authority 归一化与速率窗口。

这些是纯函数与小对象，单元层可直接判；`cli/host.py` 只负责把它们接进中间件。
参考 DSH 的 `api-request-trust.ts`：来源先于身份，不采信转发头。
"""

from __future__ import annotations

import ipaddress
import re
import time
from collections import deque
from collections.abc import Callable, Iterable
from urllib.parse import urlsplit

DEFAULT_PORTS = {"http": 80, "https": 443}
_ZERO_PADDED_PORT = re.compile(r":0[0-9]+$")
# 无端口 trusted-host 只匹配 host；带端口精确匹配 authority。
Authority = str


def _literal_ip(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        return None


def _unmap(
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


def is_loopback_host(host: str) -> bool:
    """loopback：127/8、::1、localhost、IPv4-mapped 的 127.0.0.1。"""
    lowered = host.strip("[]").lower()
    if lowered == "localhost":
        return True
    ip = _literal_ip(lowered)
    return ip is not None and _unmap(ip).is_loopback


def is_wildcard_host(host: str) -> bool:
    """通配绑定：0.0.0.0、::、以及 IPv4-mapped 的通配。"""
    ip = _literal_ip(host.strip("[]"))
    if ip is None:
        return False
    return _unmap(ip).is_unspecified


def is_bindable_literal(host: str) -> bool:
    """`--host` 只接受 loopback 或具体接口 IP 字面量（`localhost` 也算）。"""
    return host == "localhost" or _literal_ip(host) is not None


def _serialize(host: str, port: int | None) -> str:
    rendered = f"[{host}]" if ":" in host else host
    return rendered if port is None else f"{rendered}:{port}"


def normalize_authority(raw: str) -> str | None:
    """把 `host` / `host:port` 归一化；非法条目返回 `None`。

    显式拒绝：percent-encoding、zero-padded 端口、未加方括号的 IPv6、解析后序列化改变写法。
    """
    if not raw or "%" in raw or "@" in raw:
        return None
    if raw.startswith("[") != ("]" in raw):
        return None
    split = urlsplit("//" + raw)
    if split.scheme or split.path not in ("", "/") or split.query or split.fragment:
        return None
    try:
        host = split.hostname
        port = split.port
    except ValueError:
        return None
    if host is None:
        return None
    if any(character.isspace() or ord(character) < 0x20 for character in host):
        return None
    if _ZERO_PADDED_PORT.search(raw):
        return None
    if ":" in host and not (raw.startswith("[") and "]" in raw):
        return None
    try:
        host = host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return None
    if port is not None and not 1 <= port <= 65535:
        return None
    rendered = _serialize(host, port)
    if rendered != raw.lower():
        return None
    return rendered


def parse_trusted_hosts(entries: Iterable[str]) -> tuple[str, ...] | None:
    """全部条目都能归一化才返回 tuple；任一条非法返回 `None`。"""
    parsed: list[str] = []
    for entry in entries:
        normalized = normalize_authority(entry)
        if normalized is None:
            return None
        parsed.append(normalized)
    return tuple(parsed)


def _entry_has_port(entry: str) -> bool:
    return "]:" in entry if entry.startswith("[") else ":" in entry


def host_header_allowed(
    host_header: str | None, *, bind_host: str, trusted: tuple[str, ...]
) -> bool:
    """Host 必须是 loopback、绑定地址字面量或 trusted-host 之一。"""
    if host_header is None:
        return False
    authority = normalize_authority(host_header)
    if authority is None:
        return False
    split = urlsplit("//" + authority)
    host_only = (split.hostname or "").lower()
    if is_loopback_host(host_only):
        return True
    if host_only == bind_host.strip("[]").lower():
        # 绑定地址是具体接口字面量时只比 host，不限端口。
        return True
    for entry in trusted:
        if _entry_has_port(entry):
            if entry == authority:
                return True
        elif entry == host_only:
            return True
    return False


def origin_matches_host(origin: str, host_header: str | None) -> bool:
    """`Origin` 的 authority 与 Host 相同（默认端口按 Origin 的 scheme 归一化）。"""
    if host_header is None:
        return False
    split = urlsplit(origin)
    scheme = split.scheme.lower()
    if scheme not in DEFAULT_PORTS or not split.hostname:
        return False
    try:
        origin_port = split.port if split.port is not None else DEFAULT_PORTS[scheme]
    except ValueError:
        return False
    try:
        host_split = urlsplit("//" + host_header)
        host = host_split.hostname
        host_port = host_split.port
    except ValueError:
        return False
    if host is None:
        return False
    if host.lower() != split.hostname.lower():
        return False
    if host_port is None:
        # Host 没写端口：按 Origin 的 scheme 归一化后的默认端口比较。
        return origin_port == DEFAULT_PORTS[scheme]
    return host_port == origin_port


class SlidingWindow:
    """按 key 的滑动窗口计数：`limit` 次 / `window_seconds` 秒。"""

    def __init__(
        self,
        limit: int,
        window_seconds: float = 60.0,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def hit(self, key: str) -> bool:
        """记一次并返回是否仍在限额内；超限时不记（避免窗口被永久占满）。"""
        now = self._clock()
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] >= self.window_seconds:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True

    def retry_after(self, key: str) -> int:
        hits = self._hits.get(key)
        if not hits:
            return 1
        remaining = self.window_seconds - (self._clock() - hits[0])
        return max(1, int(remaining + 0.999))
