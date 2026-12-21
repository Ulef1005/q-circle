"""Install isolation before collection imports any application code."""
import ipaddress
import os
import socket
import tempfile
from pathlib import Path

import pytest

REAL_DATA = (Path.home() / ".local/share").resolve()


def assert_safe(path: str) -> None:
    resolved = Path(path).expanduser().resolve()
    if resolved.is_relative_to(REAL_DATA):
        raise RuntimeError(f"Tests refuse APP_DB under the real home data directory: {resolved}")


if os.environ.get("APP_DB"):
    assert_safe(os.environ["APP_DB"])
_temp = tempfile.TemporaryDirectory(prefix="__APP_SLUG__-tests-")
_previous_db = os.environ.get("APP_DB")
os.environ["APP_DB"] = str(Path(_temp.name) / "app.db")
assert_safe(os.environ["APP_DB"])
_original_connect = socket.socket.connect
_original_connect_ex = socket.socket.connect_ex


def check_address(sock, address):
    if sock.family == socket.AF_UNIX:
        return
    host = address[0]
    if host == "localhost":
        return
    try:
        if ipaddress.ip_address(host).is_loopback:
            return
    except ValueError:
        pass
    raise RuntimeError(f"Network blocked during tests: {host}")


def blocked_connect(sock, address):
    check_address(sock, address)
    return _original_connect(sock, address)


def blocked_connect_ex(sock, address):
    check_address(sock, address)
    return _original_connect_ex(sock, address)


socket.socket.connect = blocked_connect
socket.socket.connect_ex = blocked_connect_ex


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    path = tmp_path / "app.db"
    assert_safe(str(path))
    monkeypatch.setenv("APP_DB", str(path))
    for name in list(os.environ):
        if name.startswith("APP_TOKEN_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("APP_TOKEN_TEST", "test-token")
    return path


def pytest_unconfigure(config):
    socket.socket.connect = _original_connect
    socket.socket.connect_ex = _original_connect_ex
    if _previous_db is None:
        os.environ.pop("APP_DB", None)
    else:
        os.environ["APP_DB"] = _previous_db
    _temp.cleanup()
