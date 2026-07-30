from __future__ import annotations

import logging
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import quote

from .provisioning_client import ProvisioningClient, ProvisioningHttpError
from .provisioning_contracts import ContractError, ExchangeIdentity, normalize_origin
from .provisioning_store import PendingGrant, ProvisioningStore


LOGGER = logging.getLogger("wb-umec-mqtt-v3-agent.provisioning")


@dataclass
class ProvisioningStatus:
    state: str = "unconfigured"
    error_code: str | None = None
    user_code: str | None = None
    verification_uri_complete: str | None = None
    activation_url: str | None = None
    expires_at: float | None = None

    def public(self) -> dict[str, Any]:
        return {"state": self.state, "errorCode": self.error_code, "userCode": self.user_code,
                "verificationUriComplete": self.verification_uri_complete, "activationUrl": self.activation_url,
                "expiresAt": self.expires_at}


class ProvisioningCoordinator:
    """Single-operation controller; secrets are confined to the worker stack."""
    def __init__(self, store: ProvisioningStore, client: ProvisioningClient | None = None,
                 *, clock: Callable[[], float] = time.time, sleeper: Callable[[float], None] = time.sleep,
                 installed: Callable[[], None] | None = None,
                 hardware_identity_provider: Callable[[], dict[str, Any]]) -> None:
        self.store, self.client, self.clock, self.sleeper = store, client or ProvisioningClient(), clock, sleeper
        self.installed = installed
        self.hardware_identity_provider = hardware_identity_provider
        if store.active.exists():
            initial_state = "connected" if store.inventory_accepted() else "mqtt_connecting"
        else:
            initial_state = "unconfigured"
        self.status = ProvisioningStatus(initial_state)
        self._lock, self._commit_lock, self._thread = threading.Lock(), threading.Lock(), None
        self._operation_id = 0
        pending = self.store.load_pending(self.clock())
        if pending is not None:
            self.store.clear_pending()
            LOGGER.info("discarded pending device grant after controller restart")

    def start(self, origin_value: str) -> dict[str, Any]:
        origin = normalize_origin(origin_value)
        with self._lock:
            if self._thread and self._thread.is_alive(): raise ValueError("provisioning_in_progress")
            self._operation_id += 1
            operation_id = self._operation_id
            self.status = ProvisioningStatus("discovering")
            self._thread = threading.Thread(target=self._run, args=(origin, operation_id), daemon=True, name="umec-device-flow")
            self._thread.start()
        return self.status.public()

    def reset(self) -> dict[str, Any]:
        with self._commit_lock:
            with self._lock:
                self._operation_id += 1
                self._thread = None
                self.store.reset_local()
                self.status = ProvisioningStatus()
                return self.status.public()

    def public_status(self) -> dict[str, Any]:
        with self._lock: return self.status.public()

    def mark_connected(self) -> None:
        """Complete the active flow after the platform acknowledges inventory."""
        with self._lock:
            if self.status.state != "mqtt_connecting":
                return
            self.store.mark_inventory_accepted()
            self.status.state = "connected"
            self.status.error_code = None

    def _is_current(self, operation_id: int) -> bool:
        with self._lock:
            return operation_id == self._operation_id

    def _set(self, operation_id: int, state: str, **values: Any) -> bool:
        with self._lock:
            if operation_id != self._operation_id:
                return False
            self.status.state = state
            for key, value in values.items(): setattr(self.status, key, value)
            return True

    def _run(self, origin: str, operation_id: int) -> None:
        access_token = None
        try:
            hardware_identity = self.hardware_identity_provider()
            discovery, oidc = self.client.discover(origin)
            if not self._is_current(operation_id): return
            auth = self.client.authorize(oidc)
            if not self._is_current(operation_id): return
            browser = self.client.create_browser_session(discovery, auth.user_code)
            if not self._is_current(operation_id): return
            expires_at = self.clock() + min(auth.expires_in, browser.expires_in)
            if not self._await_user_if_current(
                operation_id,
                PendingGrant(origin, auth.device_code, expires_at, auth.interval, browser.session_id),
                user_code=auth.user_code,
                verification_uri_complete=auth.verification_uri_complete,
                activation_url=origin + "/activate?user_code=" + quote(auth.user_code, safe="-")
                + "#activation_handle=" + browser.handle,
            ):
                return
            interval = auth.interval
            while self.clock() < expires_at:
                self.sleeper(interval)
                if not self._is_current(operation_id): return
                try: access_token = self.client.poll(oidc, auth.device_code)
                except ProvisioningHttpError as exc:
                    if exc.code == "authorization_pending": continue
                    if exc.code == "slow_down": interval += 5; continue
                    raise
                break
            if not access_token: raise ProvisioningHttpError("expired_token")
            if not self._set(operation_id, "authorized", user_code=None, verification_uri_complete=None): return
            if not self._set(operation_id, "exchanging"): return
            key, csr = self.store.prepare_key_and_csr()
            if not self._is_current(operation_id): return
            idempotency_key = secrets.token_hex(16)
            reenrollment_device_id = self.store.reenrollment_device_id()
            for attempt in range(3):
                try:
                    identity = self.client.exchange(
                        discovery, access_token, csr, idempotency_key,
                        browser.session_id, browser.write_token,
                        hardware_identity=hardware_identity,
                        device_id=reenrollment_device_id,
                    )
                    break
                except ProvisioningHttpError as exc:
                    if not exc.ambiguous or attempt == 2: raise
                    self.sleeper(1 << attempt)
                    if not self._is_current(operation_id): return
            access_token = None
            if not self._install_if_current(operation_id, identity, key, origin): return
        except (ContractError, ProvisioningHttpError, ValueError, OSError) as exc:
            if self._is_current(operation_id):
                code = getattr(exc, "code", "provisioning_failed")
                self.store.clear_pending()
                self._set(operation_id, "unconfigured", error_code=code, user_code=None, verification_uri_complete=None, expires_at=None)
        finally:
            access_token = None

    def _await_user_if_current(
        self,
        operation_id: int,
        pending: PendingGrant,
        *,
        user_code: str,
        verification_uri_complete: str,
        activation_url: str,
    ) -> bool:
        with self._commit_lock:
            with self._lock:
                if operation_id != self._operation_id:
                    return False
                self.store.save_pending(pending)
                self.status.state = "awaiting_user"
                self.status.user_code = user_code
                self.status.verification_uri_complete = verification_uri_complete
                self.status.activation_url = activation_url
                self.status.expires_at = pending.expires_at
                self.status.error_code = None
                return True

    def _install_if_current(
        self,
        operation_id: int,
        identity: ExchangeIdentity,
        key: bytes,
        platform_origin: str,
    ) -> bool:
        with self._commit_lock:
            with self._lock:
                if operation_id != self._operation_id:
                    return False
            self.store.install(identity, key, platform_origin)
            self.store.clear_pending()
            with self._lock:
                self.status.state = "mqtt_connecting"
                self.status.expires_at = None
            if self.installed:
                self.installed()
            return True
