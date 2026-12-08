"""单元层：authority 归一化、Host/Origin 栅栏、速率窗口与慢读者队列。"""

from __future__ import annotations

import pytest

from mini_harness.cli.host_trust import (
    SlidingWindow,
    host_header_allowed,
    is_bindable_literal,
    is_loopback_host,
    is_wildcard_host,
    normalize_authority,
    origin_matches_host,
    parse_trusted_hosts,
)
from mini_harness.events.record import EventRecord
from mini_harness.session.host import EVENT_QUEUE_MAX, HostSession


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("app.example", "app.example"),
        ("APP.example:8443", "app.example:8443"),
        ("[::1]", "[::1]"),
        ("[::1]:8443", "[::1]:8443"),
        ("127.0.0.1:19410", "127.0.0.1:19410"),
    ],
)
def test_normalize_authority_accepts_round_trip_forms(raw: str, expected: str) -> None:
    assert normalize_authority(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "app.example:0443",
        "%61pp.example",
        "app.example/path",
        "user@app.example",
        "::1",
        "app.example:",
        "app.example:0",
        "app.example:70000",
        "https://app.example",
        "app.example?x=1",
    ],
)
def test_normalize_authority_rejects_changed_forms(raw: str) -> None:
    assert normalize_authority(raw) is None


def test_trusted_hosts_are_all_or_nothing() -> None:
    assert parse_trusted_hosts(["a.example", "b.example:8443"]) == (
        "a.example",
        "b.example:8443",
    )
    assert parse_trusted_hosts(["a.example", "bad host"]) is None


def test_loopback_and_wildcard_classification() -> None:
    for host in ("127.0.0.5", "::1", "localhost", "::ffff:127.0.0.1"):
        assert is_loopback_host(host), host
    for host in ("10.0.0.1", "192.168.1.2", "example.com"):
        assert not is_loopback_host(host), host
    for host in ("0.0.0.0", "::", "::ffff:0.0.0.0"):
        assert is_wildcard_host(host), host
    assert not is_wildcard_host("127.0.0.1")
    assert is_bindable_literal("192.168.1.2")
    assert is_bindable_literal("localhost")
    assert not is_bindable_literal("example.com")


def test_host_fence_accepts_loopback_bind_and_trusted_authorities() -> None:
    trusted = ("app.example", "second.example:8443")
    assert host_header_allowed("127.0.0.1:19410", bind_host="127.0.0.1", trusted=())
    assert host_header_allowed("localhost:19410", bind_host="127.0.0.1", trusted=())
    assert host_header_allowed("[::1]:19410", bind_host="127.0.0.1", trusted=())
    assert host_header_allowed("192.168.1.10:19410", bind_host="192.168.1.10", trusted=())
    assert host_header_allowed("app.example", bind_host="127.0.0.1", trusted=trusted)
    assert host_header_allowed("app.example:9443", bind_host="127.0.0.1", trusted=trusted)
    assert host_header_allowed("second.example:8443", bind_host="127.0.0.1", trusted=trusted)
    assert not host_header_allowed("second.example:9443", bind_host="127.0.0.1", trusted=trusted)
    assert not host_header_allowed("evil.example", bind_host="127.0.0.1", trusted=trusted)
    assert not host_header_allowed(None, bind_host="127.0.0.1", trusted=trusted)


def test_origin_must_share_the_host_authority() -> None:
    assert origin_matches_host("http://127.0.0.1:19410", "127.0.0.1:19410")
    assert origin_matches_host("http://127.0.0.1", "127.0.0.1")
    assert origin_matches_host("https://app.example", "app.example")
    assert origin_matches_host("https://app.example:8443", "app.example:8443")
    assert not origin_matches_host("https://app.example:8443", "app.example")
    assert not origin_matches_host("http://127.0.0.1:19411", "127.0.0.1:19410")
    assert not origin_matches_host("https://evil.example", "app.example")
    assert not origin_matches_host("ftp://app.example", "app.example")


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_sliding_window_limit_retry_after_and_independent_keys() -> None:
    clock = _Clock()
    window = SlidingWindow(2, 60.0, clock=clock)

    assert window.hit("a")
    assert window.hit("a")
    assert not window.hit("a")
    assert window.hit("b")
    assert window.retry_after("a") == 60

    clock.now = 61.0
    assert window.hit("a")
    assert window.retry_after("a") == 60


def test_slow_reader_queue_is_bounded_and_marked() -> None:
    handle = HostSession.__new__(HostSession)
    handle.event_subscribers = set()
    handle.slow_consumers = set()
    queue = handle.subscribe_events()

    record = EventRecord(
        schema_version=2,
        type="user/message",
        session_id="0" * 32,
        seq=1,
        ts="2026-12-08T00:00:00+00:00",
        payload={"content": "x"},
    )
    for _ in range(EVENT_QUEUE_MAX):
        handle.publish_event(record)
    assert queue.qsize() == EVENT_QUEUE_MAX
    assert queue not in handle.slow_consumers

    handle.publish_event(record)
    assert queue in handle.slow_consumers
    assert queue.qsize() == EVENT_QUEUE_MAX

    handle.unsubscribe_events(queue)
    assert queue not in handle.slow_consumers
    assert queue not in handle.event_subscribers
