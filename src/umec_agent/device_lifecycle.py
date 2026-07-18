from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Callable, Protocol

from .config import AgentConfig, public_config_payload, secret_config_payload
from .config_pair_store import write_config_pair
from .provisioning_store import ProvisioningStore
from .self_revocation import clear_provisioned_profile


class DeviceLifecyclePort(Protocol):
    def public_status(self) -> dict[str, Any]: ...

    def start(self, origin: str) -> dict[str, Any]: ...

    def reset(self) -> dict[str, Any]: ...


class ConfigLockPort(Protocol):
    def __enter__(self) -> Any: ...

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None: ...


class ProvisioningFlowPort(Protocol):
    def public_status(self) -> dict[str, Any]: ...

    def start(self, origin: str) -> dict[str, Any]: ...

    def reset(self) -> dict[str, Any]: ...

    def mark_connected(self) -> None: ...


class SelfRevocationPort(Protocol):
    def disconnect(self, cleanup_local: Callable[[], dict[str, Any]]) -> dict[str, Any]: ...

    def discard_revoked_identity(self, cleanup_local: Callable[[], dict[str, Any]]) -> dict[str, Any]: ...


class DeviceLifecycle:
    """Application use case for controller provisioning and local identity state."""

    def __init__(
        self,
        *,
        provisioning: ProvisioningFlowPort,
        store: ProvisioningStore,
        self_revocation: SelfRevocationPort,
        config_provider: Callable[[], AgentConfig],
        config_path: Path,
        secret_path: Path,
        status_provider: Callable[[], dict[str, Any]],
        config_updated: Callable[[AgentConfig], None] | None = None,
        restart_requested: Callable[[], None] | None = None,
        config_lock: ConfigLockPort | None = None,
    ) -> None:
        self.provisioning = provisioning
        self.store = store
        self.self_revocation = self_revocation
        self.config_provider = config_provider
        self.config_path = config_path
        self.secret_path = secret_path
        self.status_provider = status_provider
        self.config_updated = config_updated
        self.restart_requested = restart_requested
        self.config_lock = config_lock or threading.RLock()

    def public_status(self) -> dict[str, Any]:
        payload = self.provisioning.public_status()
        if payload.get("state") != "unconfigured":
            return payload
        config = self.config_provider()
        runtime = self.status_provider()
        if runtime.get("platformMqttConnected") and (
            config.platform.username or config.platform.mtls_configured
        ):
            return {
                "state": "connected_manual_or_imported",
                "errorCode": None,
                "userCode": None,
                "verificationUriComplete": None,
                "activationUrl": None,
                "expiresAt": None,
            }
        return payload

    def start(self, origin: str) -> dict[str, Any]:
        return self.provisioning.start(origin)

    def reset(self) -> dict[str, Any]:
        return self.self_revocation.disconnect(self._cleanup_local_identity)

    def discard_revoked_identity(self) -> dict[str, Any]:
        return self.self_revocation.discard_revoked_identity(self._cleanup_local_identity)

    def recover_pending_decommission(self) -> bool:
        if self.store.load_decommission() is None:
            return False
        self.self_revocation.disconnect(self._cleanup_local_identity)
        return True

    def _cleanup_local_identity(self) -> dict[str, Any]:
        with self.config_lock:
            self.store.preserve_active_device_id()
            updated = clear_provisioned_profile(
                self.config_provider(),
                config_path=self.config_path,
                secret_path=self.secret_path,
            )
            if self.config_updated is not None:
                self.config_updated(updated)
        return self.provisioning.reset()

    def mark_connected(self) -> None:
        self.provisioning.mark_connected()

    def activate_installed_identity(self) -> None:
        with self.config_lock:
            connection = self._active_connection()
            current = self.config_provider()
            public = public_config_payload(current)
            public["platform"] = {
                "host": connection["host"],
                "port": connection["port"],
                "tenant": connection["tenant_id"],
                "device_id": connection["device_id"],
                "tls": True,
                "ca_file": None,
                "insecure_tls": False,
                "transport": "tcp",
                "websocket_path": "/mqtt",
                "protocol_version": "3.1.1",
                "client_cert_file": str(self.store.active / "certificate.pem"),
                "client_key_file": str(self.store.active / "private-key.pem"),
                "assigned_d2p_topic": connection["d2p_topic"],
                "assigned_p2d_topic": connection["p2d_topic"],
                "provisioned": True,
            }
            secret = secret_config_payload(current)
            secret["platform"]["username"] = connection["username"]
            secret["platform"]["password"] = connection["password"]
            write_config_pair(
                self.config_path,
                public,
                0o600,
                self.secret_path,
                secret,
                0o600,
            )
            if self.restart_requested is not None:
                self.restart_requested()

    def _active_connection(self) -> dict[str, Any]:
        path = self.store.active / "connection.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        required = {"host", "port", "tenant_id", "device_id", "d2p_topic", "p2d_topic", "username", "password"}
        if not isinstance(payload, dict) or not required <= set(payload):
            raise ValueError("installed identity connection profile is invalid")
        if payload["username"] != payload.get("principal") or not isinstance(payload["password"], str) or not payload["password"]:
            raise ValueError("installed identity connection profile is invalid")
        return payload
