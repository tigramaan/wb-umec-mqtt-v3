"""Resolve the official HomeUI session through its root-owned local backend."""

from __future__ import annotations

import http.client
import socket
import struct
from collections.abc import Mapping


AUTH_SOCKET = "/tmp/wb-homeui.socket"
ROLES = {"user", "operator", "admin"}
PEER_CREDENTIALS = struct.Struct("=iII")


def peer_uid(connection: socket.socket) -> int:
    try:
        raw = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, PEER_CREDENTIALS.size)
        _, uid, _ = PEER_CREDENTIALS.unpack(raw)
        return uid
    except (AttributeError, OSError, struct.error):
        return -1


class HomeUiUnavailable(OSError):
    pass


class HomeUiConnection(http.client.HTTPConnection):
    def __init__(self, path: str) -> None:
        super().__init__("localhost", timeout=1.5)
        self.path = path

    def connect(self) -> None:
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            connection.settimeout(self.timeout)
            connection.connect(self.path)
            if peer_uid(connection) != 0:
                raise HomeUiUnavailable("HomeUI authentication backend must run as root")
        except OSError:
            connection.close()
            raise
        self.sock = connection


class StockHomeUiAuth:
    def __init__(self, proxy_uid: int, proxy_gid: int, path: str = AUTH_SOCKET) -> None:
        self.proxy_uid = proxy_uid
        self.proxy_gid = proxy_gid
        self.path = path

    @classmethod
    def for_nginx(cls) -> StockHomeUiAuth:
        import pwd

        try:
            nginx = pwd.getpwnam("www-data")
        except KeyError as exc:
            raise HomeUiUnavailable("Wiren Board nginx account www-data is missing") from exc
        return cls(nginx.pw_uid, nginx.pw_gid)

    def role(self, uid: int, headers: Mapping[str, str]) -> str | None:
        if uid != self.proxy_uid or headers.get("X-Umec-Request") != "1":
            return None
        auth_headers = {
            "Required-User-Type": "user",
            "Allow-Unauthorized-Get": "false",
            "Cookie": headers.get("Cookie", ""),
            "X-Real-IP": headers.get("X-Real-IP", ""),
        }
        backend = HomeUiConnection(self.path)
        try:
            backend.request("GET", "/auth/check", headers=auth_headers)
            with backend.getresponse() as response:
                status = response.status
                role = response.getheader("Wb-User-Type")
        except (OSError, http.client.HTTPException, ValueError) as exc:
            raise HomeUiUnavailable("HomeUI authentication failed") from exc
        finally:
            backend.close()
        if status in (401, 403):
            return None
        if status != 200:
            raise HomeUiUnavailable("Unexpected HomeUI authentication response")
        # With the strict auth request above HomeUI omits the role only on first setup,
        # when its user database is empty and the built-in UI acts as Administrator.
        if role is None:
            return "admin"
        return role if role in ROLES else None
