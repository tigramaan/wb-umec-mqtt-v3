from __future__ import annotations

import argparse
import base64
import json
import secrets
import ssl
import sys
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from .config import AgentConfig, DEFAULT_CONFIG_PATH, DEFAULT_SECRET_PATH, load_config
from .config_store import apply_config_update
from .provisioning_contracts import normalize_origin
from .provisioning_store import PendingDecommission, ProvisioningStore


SELF_REVOCATION_PATH = "/api/v1/device-provisioning/self-revocations"
SELF_REVOCATION_REASON = "operator_disconnect"
ACCEPTED_SERVER_STATES = {
    "revoking",
    "broker_disabled",
    "binding_removed",
    "archived",
    "revoked",
}


class SelfRevocationError(RuntimeError):
    def __init__(self, code: str, *, retryable: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable


@dataclass(frozen=True)
class SelfRevocationAcceptance:
    operation_id: str
    state: str


class SelfRevocationClient:
    """Certificate-signed public API adapter. It never sends the private key."""

    def __init__(self, *, timeout: float = 15.0, opener: Any | None = None) -> None:
        self.timeout = timeout
        self.opener = opener or urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ssl.create_default_context())
        )

    def revoke(
        self,
        pending: PendingDecommission,
        *,
        certificate_path: Path,
        private_key_path: Path,
    ) -> SelfRevocationAcceptance:
        certificate, private_key = _identity_material(certificate_path, private_key_path)
        canonical = canonical_self_revocation(pending)
        signature = private_key.sign(canonical.encode("utf-8"), ec.ECDSA(hashes.SHA256()))
        certificate_proof = _base64url(certificate.public_bytes(serialization.Encoding.DER))
        signature_proof = _base64url(signature)
        if not 512 <= len(certificate_proof) <= 8192 or not 64 <= len(signature_proof) <= 512:
            raise SelfRevocationError("local_identity_contract_invalid")
        body = json.dumps(
            {
                "expectedGeneration": pending.expected_generation,
                "reason": SELF_REVOCATION_REASON,
            },
            separators=(",", ":"),
        ).encode("utf-8")
        request = urllib.request.Request(
            normalize_origin(pending.platform_origin) + SELF_REVOCATION_PATH,
            data=body,
            method="POST",
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Idempotency-Key": pending.idempotency_key,
                "X-UMEC-Device-Certificate": certificate_proof,
                "X-UMEC-Device-Signature": signature_proof,
            },
        )
        raw = self._request(request)
        if (
            not isinstance(raw, dict)
            or set(raw) != {"operationId", "state"}
            or raw.get("operationId") != pending.idempotency_key
            or raw.get("state") not in ACCEPTED_SERVER_STATES
        ):
            raise SelfRevocationError("invalid_self_revocation_response", retryable=True)
        return SelfRevocationAcceptance(raw["operationId"], raw["state"])

    def _request(self, request: urllib.request.Request) -> Any:
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                if response.status not in (200, 202):
                    raise SelfRevocationError("self_revocation_unavailable", retryable=True)
                data = response.read(16385)
                if len(data) > 16384:
                    raise SelfRevocationError("self_revocation_response_too_large", retryable=True)
                return json.loads(data.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            code = _http_error_code(exc)
            retryable = exc.code >= 500 or exc.code in {408, 425, 429}
            raise SelfRevocationError(code, retryable=retryable) from None
        except SelfRevocationError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError, ssl.SSLError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise SelfRevocationError("self_revocation_unavailable", retryable=True) from exc


class SelfRevocationCoordinator:
    """Durable application flow for remote acceptance followed by local cleanup."""

    def __init__(self, store: ProvisioningStore, client: SelfRevocationClient | None = None) -> None:
        self.store = store
        self.client = client or SelfRevocationClient()
        self._lock = threading.Lock()

    def disconnect(self, cleanup_local: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        with self._lock:
            pending = self.store.load_decommission()
            if pending is None:
                pending = self._new_request()
                self.store.save_decommission(pending)
            if pending.state == "requested":
                acceptance = self.client.revoke(
                    pending,
                    certificate_path=self.store.active / "certificate.pem",
                    private_key_path=self.store.active / "private-key.pem",
                )
                pending = replace(
                    pending,
                    state="accepted",
                    operation_id=acceptance.operation_id,
                )
                self.store.save_decommission(pending)
            result = cleanup_local()
            self.store.clear_decommission()
            return result

    def discard_revoked_identity(self, cleanup_local: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        """Broker denial proves server-side revoke; do not submit another request."""
        with self._lock:
            result = cleanup_local()
            self.store.clear_decommission()
            return result

    def _new_request(self) -> PendingDecommission:
        try:
            connection = json.loads((self.store.active / "connection.json").read_text(encoding="utf-8"))
            origin = normalize_origin(connection["platform_origin"])
            generation = connection["credential_generation"]
        except (FileNotFoundError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise SelfRevocationError("local_identity_contract_invalid") from exc
        if not isinstance(generation, int) or generation < 1:
            raise SelfRevocationError("local_identity_contract_invalid")
        return PendingDecommission(
            idempotency_key=secrets.token_hex(16),
            platform_origin=origin,
            expected_generation=generation,
            state="requested",
        )


def clear_provisioned_profile(
    current: AgentConfig,
    *,
    config_path: Path,
    secret_path: Path,
) -> AgentConfig:
    update = apply_config_update(
        current=current,
        payload={
            "config": {
                "platform": {
                    "assigned_d2p_topic": None,
                    "assigned_p2d_topic": None,
                    "ca_file": None,
                    "client_cert_file": None,
                    "client_key_file": None,
                    "provisioned": False,
                }
            },
            "credentials": {
                "platform": {
                    "remove_username": True,
                    "remove_password": True,
                    "remove_client_key_password": True,
                }
            },
        },
        config_path=config_path,
        secret_path=secret_path,
    )
    return update.config


def decommission_from_disk(
    *,
    store: ProvisioningStore,
    config_path: Path,
    secret_path: Path,
    client: SelfRevocationClient | None = None,
) -> bool:
    if not store.active.exists() and store.load_decommission() is None:
        return False
    coordinator = SelfRevocationCoordinator(store, client)

    def cleanup() -> dict[str, Any]:
        current = load_config(config_path, secret_path)
        clear_provisioned_profile(current, config_path=config_path, secret_path=secret_path)
        store.reset_local()
        return {"state": "unconfigured"}

    coordinator.disconnect(cleanup)
    return True


def canonical_self_revocation(pending: PendingDecommission) -> str:
    return "\n".join(
        [
            "UMEC-SELF-REVOCATION-V1",
            "POST",
            SELF_REVOCATION_PATH,
            pending.idempotency_key,
            str(pending.expected_generation),
            SELF_REVOCATION_REASON,
        ]
    )


def _identity_material(certificate_path: Path, private_key_path: Path) -> tuple[x509.Certificate, ec.EllipticCurvePrivateKey]:
    try:
        certificate = x509.load_pem_x509_certificate(certificate_path.read_bytes())
        private_key = serialization.load_pem_private_key(private_key_path.read_bytes(), password=None)
    except (OSError, ValueError, TypeError) as exc:
        raise SelfRevocationError("local_identity_contract_invalid") from exc
    if not isinstance(private_key, ec.EllipticCurvePrivateKey) or not isinstance(private_key.curve, ec.SECP256R1):
        raise SelfRevocationError("local_identity_contract_invalid")
    if certificate.public_key().public_numbers() != private_key.public_key().public_numbers():
        raise SelfRevocationError("local_identity_contract_invalid")
    return certificate, private_key


def _base64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _http_error_code(error: urllib.error.HTTPError) -> str:
    try:
        body = json.loads(error.read(16384).decode("utf-8"))
        bounded = body.get("error") if isinstance(body, dict) else None
        code = bounded.get("code") if isinstance(bounded, dict) else None
        if isinstance(code, str) and 3 <= len(code) <= 64:
            return code
    except (ValueError, UnicodeDecodeError):
        pass
    return "self_revocation_denied" if error.code < 500 else "self_revocation_unavailable"


def main() -> int:
    parser = argparse.ArgumentParser(description="Decommission a provisioned UMEC MQTT v3 identity")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    parser.add_argument("--secret", default=str(DEFAULT_SECRET_PATH))
    parser.add_argument("--store", default="/var/lib/wb-umec-mqtt-v3-agent/provisioning")
    args = parser.parse_args()
    try:
        decommission_from_disk(
            store=ProvisioningStore(Path(args.store)),
            config_path=Path(args.config),
            secret_path=Path(args.secret),
        )
    except SelfRevocationError as exc:
        print(f"UMEC self-revocation failed: {exc.code}", file=sys.stderr)
        return 75 if exc.retryable else 78
    except (OSError, TypeError, ValueError):
        print("UMEC self-revocation failed: local_identity_contract_invalid", file=sys.stderr)
        return 78
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
