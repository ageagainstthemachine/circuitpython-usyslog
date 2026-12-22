"""Runs the portable checks under pytest, plus tests that need a real network socket."""

import re
import socket
import sys
import tomllib
import types
from pathlib import Path

import portable_checks
import pytest

import usyslog

ROOT = Path(__file__).parent.parent


@pytest.mark.parametrize("check", [c for _, c in portable_checks.CHECKS],
                         ids=[n for n, _ in portable_checks.CHECKS])
def test_portable(check):
    check()


def test_message_arrives_over_real_udp():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
        server.bind(("127.0.0.1", 0))
        server.settimeout(5)
        port = server.getsockname()[1]
        with usyslog.UDPClient(
            socket, "127.0.0.1", port, tag="app", hostname="dev", include_timestamp=False
        ) as client:
            client.warning("hello")
        assert server.recv(2048) == b"<12>dev app: hello"


def test_versions_match():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == usyslog.__version__


def test_readme_example_runs(monkeypatch):
    sockets = []

    class Pool(portable_checks.FakePool):
        def __init__(self, radio):
            pass

        def socket(self, family, kind):
            sockets.append(super().socket(family, kind))
            return sockets[-1]

    radio = types.SimpleNamespace(connect=lambda ssid, password: None)
    monkeypatch.setitem(sys.modules, "wifi", types.SimpleNamespace(radio=radio))
    monkeypatch.setitem(sys.modules, "socketpool", types.SimpleNamespace(SocketPool=Pool))
    monkeypatch.setattr(usyslog, "time", portable_checks.FakeTime)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    exec(re.search(r"```python\n(.*?)```", readme, re.S).group(1), {})
    messages = [data.decode() for data, _ in sockets[0].sent]
    assert len(messages) == 3 and sockets[0].closed
    assert f"`{messages[0]}`" in readme
