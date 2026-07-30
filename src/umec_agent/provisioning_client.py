from __future__ import annotations

import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from .provisioning_contracts import (
    CLIENT_ID,
    SCOPE,
    Discovery,
    ExchangeIdentity,
    OidcMetadata,
    normalize_hardware_identity,
    parse_discovery,
    parse_exchange,
    parse_oidc,
)


DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"


class ProvisioningHttpError(RuntimeError):
    def __init__(self, code: str, status: int | None = None, request_id: str | None = None, *, ambiguous: bool = False) -> None:
        super().__init__(code)
        self.code, self.status, self.request_id, self.ambiguous = code, status, request_id, ambiguous


@dataclass(frozen=True)
class DeviceAuthorization:
    device_code: str
    user_code: str
    verification_uri_complete: str
    expires_in: int
    interval: int


@dataclass(frozen=True)
class BrowserSession:
    session_id: str
    handle: str
    write_token: str
    expires_in: int


class ProvisioningClient:
    def __init__(self, *, timeout: float = 15.0, opener: Any | None = None) -> None:
        self.timeout = timeout
        self.opener = opener or urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl.create_default_context()))

    def discover(self, origin: str) -> tuple[Discovery, OidcMetadata]:
        discovery = parse_discovery(origin, self._json("GET", origin + "/.well-known/umec-iot"))
        metadata = parse_oidc(discovery, self._json("GET", discovery.issuer + "/.well-known/openid-configuration"))
        return discovery, metadata

    def authorize(self, metadata: OidcMetadata) -> DeviceAuthorization:
        raw = self._form(metadata.device_authorization_endpoint, {"client_id": CLIENT_ID, "scope": SCOPE})
        allowed = {"device_code", "user_code", "verification_uri", "verification_uri_complete", "expires_in", "interval"}
        if not isinstance(raw, dict) or not set(raw) <= allowed:
            raise ProvisioningHttpError("invalid_device_authorization")
        code, user, complete = raw.get("device_code"), raw.get("user_code"), raw.get("verification_uri_complete")
        expires, interval = raw.get("expires_in"), raw.get("interval", 5)
        if not all(isinstance(x, str) and x for x in (code, user, complete)) or not isinstance(expires, int) or expires <= 0 or not isinstance(interval, int) or interval < 1:
            raise ProvisioningHttpError("invalid_device_authorization")
        return DeviceAuthorization(code, user, complete, expires, interval)

    def poll(self, metadata: OidcMetadata, device_code: str) -> str | None:
        try:
            raw = self._form(metadata.token_endpoint, {"grant_type": DEVICE_GRANT, "client_id": CLIENT_ID, "device_code": device_code})
        except ProvisioningHttpError as exc:
            if exc.code in {"authorization_pending", "slow_down", "access_denied", "expired_token"}:
                raise
            raise ProvisioningHttpError("token_service_unavailable", exc.status) from exc
        token = raw.get("access_token") if isinstance(raw, dict) else None
        if not isinstance(token, str) or not token:
            raise ProvisioningHttpError("invalid_token_response")
        return token

    def create_browser_session(self, discovery: Discovery, user_code: str) -> BrowserSession:
        raw = self._json("POST", discovery.provisioning_api + "/browser-sessions", {"userCode": user_code})
        expected = {"sessionId", "handle", "writeToken", "expiresAt", "expiresIn"}
        if not isinstance(raw, dict) or set(raw) != expected:
            raise ProvisioningHttpError("invalid_browser_session")
        session_id, handle, write_token = raw.get("sessionId"), raw.get("handle"), raw.get("writeToken")
        if (not isinstance(session_id, str) or not isinstance(handle, str) or not isinstance(write_token, str)
                or len(handle) != 43 or len(write_token) != 43 or handle == write_token
                or raw.get("expiresIn") != 300 or not isinstance(raw.get("expiresAt"), str)):
            raise ProvisioningHttpError("invalid_browser_session")
        return BrowserSession(session_id, handle, write_token, 300)

    def exchange(self, discovery: Discovery, access_token: str, csr: str, idempotency_key: str,
                 browser_session_id: str | None = None, browser_session_proof: str | None = None,
                 *, hardware_identity: dict[str, Any], device_id: str | None = None) -> ExchangeIdentity:
        body = {"csr": csr, "hardwareIdentity": normalize_hardware_identity(hardware_identity)}
        if bool(browser_session_id) != bool(browser_session_proof):
            raise ProvisioningHttpError("invalid_browser_session")
        if browser_session_id:
            body["browserSessionId"] = browser_session_id
            body["browserSessionProof"] = browser_session_proof
        if device_id is not None:
            if re.fullmatch(r"[A-Za-z0-9_.:-]{3,128}", device_id) is None:
                raise ProvisioningHttpError("invalid_reenrollment_device_id")
            body["deviceId"] = device_id
        raw = self._json("POST", discovery.exchange_url, body, {
            "Authorization": "Bearer " + access_token, "Idempotency-Key": idempotency_key,
        }, ambiguous=True)
        return parse_exchange(raw, discovery)

    def _form(self, url: str, fields: dict[str, str]) -> Any:
        return self._request(urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode(),
                                                   headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST"))

    def _json(self, method: str, url: str, body: dict[str, Any] | None = None,
              headers: dict[str, str] | None = None, *, ambiguous: bool = False) -> Any:
        data = None if body is None else json.dumps(body, separators=(",", ":")).encode()
        request_headers = {"Accept": "application/json"}
        if data is not None: request_headers["Content-Type"] = "application/json"
        request_headers.update(headers or {})
        return self._request(urllib.request.Request(url, data=data, headers=request_headers, method=method), ambiguous=ambiguous)

    def _request(self, request: urllib.request.Request, *, ambiguous: bool = False) -> Any:
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                if response.status not in (200, 201):
                    raise ProvisioningHttpError("service_unavailable", response.status, ambiguous=ambiguous)
                data = response.read(131073)
                if len(data) > 131072: raise ProvisioningHttpError("response_too_large", response.status)
                return json.loads(data.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                raw = json.loads(exc.read(16384).decode("utf-8"))
                oauth_code = raw.get("error") if isinstance(raw.get("error"), str) else None
                bounded = raw.get("error", {}) if isinstance(raw.get("error"), dict) else {}
                code = oauth_code or bounded.get("code") or "service_unavailable"
                request_id = bounded.get("requestId")
            except Exception:
                code, request_id = "service_unavailable", None
            raise ProvisioningHttpError(str(code), exc.code, request_id, ambiguous=False) from None
        except (urllib.error.URLError, TimeoutError, OSError, ssl.SSLError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ProvisioningHttpError("tls_or_service_unavailable", ambiguous=ambiguous) from exc
