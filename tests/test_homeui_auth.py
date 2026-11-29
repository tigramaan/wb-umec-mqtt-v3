from unittest.mock import MagicMock

import pytest

from umec_agent.homeui_auth import HomeUiConnection, HomeUiUnavailable, StockHomeUiAuth


@pytest.fixture
def backend(monkeypatch):
    result = MagicMock()
    result.getresponse.return_value.__enter__.return_value = response = MagicMock()
    monkeypatch.setattr("umec_agent.homeui_auth.HomeUiConnection", lambda _path: result)
    return result, response


@pytest.mark.parametrize("status, upstream_role, expected", [
    (200, "admin", "admin"),
    (200, "operator", "operator"),
    (200, "user", "user"),
    (200, None, "admin"),
    (200, "unknown", None),
    (401, None, None),
    (403, None, None),
])
def test_stock_role_comes_from_the_homeui_session(backend, status, upstream_role, expected):
    client, response = backend
    response.status = status
    response.getheader.return_value = upstream_role
    auth = StockHomeUiAuth(proxy_uid=33, proxy_gid=33)
    headers = {"X-Umec-Request": "1", "Cookie": "id=session", "X-Real-IP": "192.0.2.5"}
    assert auth.role(33, headers) == expected
    client.request.assert_called_once_with("GET", "/auth/check", headers={
        "Required-User-Type": "user", "Allow-Unauthorized-Get": "false",
        "Cookie": "id=session", "X-Real-IP": "192.0.2.5",
    })


def test_stock_auth_requires_the_proxy_and_same_origin_client_header(backend):
    client, _ = backend
    auth = StockHomeUiAuth(proxy_uid=33, proxy_gid=33)
    assert auth.role(1000, {"X-Umec-Request": "1"}) is None
    assert auth.role(33, {}) is None
    client.request.assert_not_called()


def test_missing_homeui_backend_keeps_the_api_unavailable(backend):
    client, _ = backend
    client.request.side_effect = OSError("backend unavailable")
    with pytest.raises(HomeUiUnavailable):
        StockHomeUiAuth(proxy_uid=33, proxy_gid=33).role(33, {"X-Umec-Request": "1"})
    client.close.assert_called_once()


def test_backend_must_have_root_peer_credentials_before_a_session_is_sent(monkeypatch):
    sock = MagicMock()
    monkeypatch.setattr("umec_agent.homeui_auth.socket.socket", lambda *_args: sock)
    monkeypatch.setattr("umec_agent.homeui_auth.socket.AF_UNIX", 1, raising=False)
    monkeypatch.setattr("umec_agent.homeui_auth.peer_uid", lambda _sock: 1000)
    connection = HomeUiConnection("/tmp/wb-homeui.socket")
    with pytest.raises(HomeUiUnavailable):
        connection.connect()
    assert connection.sock is None
    sock.sendall.assert_not_called()
    sock.close.assert_called_once()
