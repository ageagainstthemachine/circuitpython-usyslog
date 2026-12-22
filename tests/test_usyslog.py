"""Runs the portable checks under pytest, plus tests that need a real network socket."""

import socket

import portable_checks
import pytest

import usyslog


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
