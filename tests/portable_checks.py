"""Behavior checks that run under both pytest and CircuitPython's Unix build.

Use only features CircuitPython has: no pytest, no CPython-only modules.
Run directly with:  MICROPYPATH=. micropython tests/portable_checks.py
"""

import sys

import usyslog


class FakeSocket:
    def __init__(self):
        self.sent = []
        self.closed = False
        self.error = None

    def sendto(self, data, address):
        if self.error is not None:
            raise self.error
        self.sent.append((data, address))
        return len(data)

    def close(self):
        self.closed = True


class FakePool:
    """Stands in for socketpool.SocketPool, which PCs do not have."""

    AF_INET = 2
    SOCK_DGRAM = 2

    def getaddrinfo(self, host, port):
        return [(self.AF_INET, self.SOCK_DGRAM, 0, "", (host, port))]

    def socket(self, family, kind):
        assert (family, kind) == (self.AF_INET, self.SOCK_DGRAM)
        return FakeSocket()


class UnixTime:
    """The Unix build's clock, with the named fields that real boards provide.

    On a board time.localtime() returns a struct_time; the Unix build returns a tuple.
    """

    @staticmethod
    def localtime():
        now = _unix_time.localtime()

        class Now:
            tm_mon, tm_mday, tm_hour, tm_min, tm_sec = now[1:6]

        return Now


if not hasattr(usyslog.time.localtime(), "tm_mon"):
    _unix_time = usyslog.time
    usyslog.time = UnixTime


class FakeTime:
    """Stands in for the time module, with a fixed date: Dec 5, 09:08:07."""

    class _Now:
        tm_mon = 12
        tm_mday = 5
        tm_hour = 9
        tm_min = 8
        tm_sec = 7

    @staticmethod
    def localtime():
        return FakeTime._Now


STAMP = b"Dec  5 09:08:07"


def make_client(**kwargs):
    return usyslog.UDPClient(FakePool(), "192.0.2.1", **kwargs)


def sent(client):
    """The packets sent so far, without their addresses."""
    return [data for data, _ in client._sock.sent]


def raises(kind, function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except kind as error:
        return error
    raise AssertionError("expected " + kind.__name__)


def with_fixed_time(function):
    def wrapper():
        real = usyslog.time
        usyslog.time = FakeTime
        try:
            function()
        finally:
            usyslog.time = real

    return wrapper


@with_fixed_time
def check_message_formats():
    cases = [
        ({}, b"<14>" + STAMP + b" hello"),
        ({"tag": "app"}, b"<14>" + STAMP + b" app: hello"),
        ({"hostname": "dev", "tag": "app"}, b"<14>" + STAMP + b" dev app: hello"),
        ({"hostname": "dev", "include_timestamp": False}, b"<14>dev hello"),
        ({"include_timestamp": False}, b"<14>hello"),
        ({"facility": usyslog.F_LOCAL7, "include_timestamp": False}, b"<190>hello"),
    ]
    for options, expected in cases:
        client = make_client(**options)
        client.log(usyslog.S_INFO, "hello")
        assert sent(client) == [expected], (options, sent(client))


@with_fixed_time
def check_overrides_apply_to_one_message():
    client = make_client(hostname="dev", tag="app")
    client.log(usyslog.S_INFO, "one", tag="t", hostname="h", include_timestamp=False)
    client.log(usyslog.S_INFO, "two")
    assert sent(client) == [b"<14>h t: one", b"<14>" + STAMP + b" dev app: two"]


def check_real_clock_timestamp_shape():
    client = make_client()
    client.info("x")
    stamp = sent(client)[0][4:19]
    assert len(stamp) == 15 and stamp[3:4] == b" " and stamp[9:10] == b":", stamp


def check_shortcut_severities():
    names = ["emergency", "alert", "critical", "error", "warning", "notice", "info", "debug"]
    client = make_client(include_timestamp=False)
    for name in names:
        getattr(client, name)("x")
    # Facility USER is 1, so priorities start at 8.
    assert sent(client) == [("<%d>x" % (8 + n)).encode() for n in range(8)]


def check_address_and_close():
    with usyslog.UDPClient(FakePool(), "192.0.2.1", 1514) as client:
        client.info("x")
        assert client._sock.sent[0][1] == ("192.0.2.1", 1514)
        assert not client._sock.closed
    assert client._sock.closed


def check_socketpool_module_is_not_needed():
    # Some boards get their pool from a library, such as adafruit_esp32spi.
    assert "socketpool" not in sys.modules
    assert not hasattr(usyslog, "socketpool")


def check_non_ascii_is_utf8():
    client = make_client(include_timestamp=False)
    client.info("21 \u00b0C")
    assert sent(client) == [b"<14>21 \xc2\xb0C"]


def check_send_errors_reach_the_caller_by_default():
    # ChronoBuddy counts failed sends by catching this error.
    client = make_client()
    client._sock.error = OSError(113)
    raises(OSError, client.info, "x")


def check_send_errors_can_be_ignored():
    client = make_client(raise_errors=False)
    assert client.info("x") is True
    client._sock.error = OSError(113)
    assert client.info("x") is False
    # Only network errors are ignored; mistakes in the calling code still show.
    client._sock.error = TypeError("bad argument")
    raises(TypeError, client.info, "x")


def check_shortcuts_accept_overrides():
    client = make_client(tag="app")
    client.error("x", tag="t", hostname="h", include_timestamp=False)
    assert sent(client) == [b"<11>h t: x"]


def check_base_class_cannot_send():
    error = raises(NotImplementedError, usyslog.SyslogClient().info, "x")
    assert "UDPClient" in str(error)


def check_existing_subclasses_keep_working():
    class OwnTransport(usyslog.SyslogClient):
        def __init__(self):
            super().__init__(include_timestamp=False)
            self._sock = FakeSocket()
            self._addr = ("192.0.2.1", 514)

    class OwnLog(usyslog.SyslogClient):
        def log(self, severity, message):
            self.last = (severity, message)

    client = OwnTransport()
    client.info("x")
    assert sent(client) == [b"<14>x"]
    client = OwnLog()
    client.info("x")
    assert client.last == (usyslog.S_INFO, "x")


def check_control_characters_are_escaped():
    client = make_client(include_timestamp=False)
    client.info("a\r\n<0>forged\x00\x1b\x7f")
    client.info("tab\tand back\\slash stay")
    client.info("x", tag="t\n", hostname="h\n")
    assert sent(client) == [
        b"<14>a\\r\\n<0>forged\\x00\\x1b\\x7f",
        b"<14>tab\tand back\\slash stay",
        b"<14>h\\n t\\n: x",
    ], sent(client)


def check_messages_that_are_not_text():
    client = make_client(include_timestamp=False)
    for value in (42, None, OSError(5)):
        client.info(value)
    assert sent(client) == [("<14>" + str(v)).encode() for v in (42, None, OSError(5))]


def check_max_length():
    client = make_client(include_timestamp=False)
    client.info("x" * 5000)
    assert len(sent(client)[0]) == 5004  # no limit unless asked for
    client = make_client(include_timestamp=False, max_length=1024)
    client.info("x" * 1020)
    client.info("x" * 1021)
    assert [len(data) for data in sent(client)] == [1024, 1024]


def check_max_length_keeps_utf8_characters_whole():
    text = "a\u00b0\u20ac"  # 1, 2 and 3 bytes long, after the 4-byte "<14>"
    whole = ("<14>" + text).encode()
    for limit, kept in ((4, 4), (5, 5), (6, 5), (7, 7), (8, 7), (9, 7), (10, 10), (11, 10)):
        client = make_client(include_timestamp=False, max_length=limit)
        client.info(text)
        assert sent(client) == [whole[:kept]], (limit, sent(client))


def check_logging_levels_are_accepted_as_severity():
    # circuitpython-escpos-server passes Python logging levels (10 to 50).
    client = make_client(include_timestamp=False)
    for level in (10, 20, 30, 40, 50):
        client.log(level, "x")
    assert sent(client) == [b"<18>x", b"<28>x", b"<38>x", b"<48>x", b"<58>x"]


CHECKS = [(name, item) for name, item in sorted(globals().items()) if name.startswith("check_")]

if __name__ == "__main__":
    for check_name, check in CHECKS:
        check()
        print("ok", check_name)
    print(len(CHECKS), "checks passed on", sys.implementation.name, sys.version)
