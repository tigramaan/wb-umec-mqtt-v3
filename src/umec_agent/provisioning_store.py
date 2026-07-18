from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .provisioning_contracts import ExchangeIdentity, normalize_origin


@dataclass(frozen=True)
class PendingGrant:
    origin: str
    device_code: str
    expires_at: float
    interval: int
    browser_session_id: str | None = None


@dataclass(frozen=True)
class PendingDecommission:
    idempotency_key: str
    platform_origin: str
    expected_generation: int
    state: str
    operation_id: str | None = None


class ProvisioningStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.pending_path = root / "pending.json"
        self.decommission_path = root / "decommission.json"
        self.reenrollment_path = root / "reenrollment.json"
        self.active = root / "active"
        self.candidate = root / "candidate"
        self.inventory_accepted_path = self.active / "inventory-accepted.json"

    def save_pending(self, pending: PendingGrant) -> None:
        self._atomic_json(self.pending_path, {key: value for key, value in asdict(pending).items() if value is not None}, 0o600)

    def load_pending(self, now: float) -> PendingGrant | None:
        try:
            raw = json.loads(self.pending_path.read_text(encoding="utf-8"))
            pending = PendingGrant(**raw)
        except (FileNotFoundError, ValueError, TypeError, json.JSONDecodeError):
            self.clear_pending()
            return None
        if pending.expires_at <= now or pending.interval < 1:
            self.clear_pending()
            return None
        return pending

    def clear_pending(self) -> None:
        try:
            self.pending_path.unlink()
        except FileNotFoundError:
            pass

    def prepare_key_and_csr(self) -> tuple[bytes, str]:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import NameOID

        key = ec.generate_private_key(ec.SECP256R1())
        key_pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption())
        csr = x509.CertificateSigningRequestBuilder().subject_name(
            x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "umec-device")])
        ).sign(key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM).decode("ascii")
        return key_pem, csr

    def install(self, identity: ExchangeIdentity, key_pem: bytes, platform_origin: str) -> None:
        if normalize_origin(platform_origin) != platform_origin:
            raise ValueError("platform_origin_invalid")
        self.root.mkdir(parents=True, mode=0o700, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=".identity-", dir=self.root))
        try:
            self._write_file(tmp / "private-key.pem", key_pem, 0o600)
            self._write_file(tmp / "certificate.pem", identity.certificate_pem.encode(), 0o600)
            self._write_file(tmp / "ca-certificate.pem", identity.ca_certificate_pem.encode(), 0o600)
            connection = {**asdict(identity), "platform_origin": platform_origin}
            self._write_file(tmp / "connection.json", json.dumps(connection, ensure_ascii=False,
                                                                   separators=(",", ":")).encode(), 0o600)
            self._fsync_dir(tmp)
            backup = self.root / ".active.previous"
            if backup.exists():
                shutil.rmtree(backup)
            if self.active.exists():
                os.replace(self.active, backup)
            try:
                os.replace(tmp, self.active)
                self._fsync_dir(self.root)
            except Exception:
                if backup.exists() and not self.active.exists():
                    os.replace(backup, self.active)
                raise
            if backup.exists():
                shutil.rmtree(backup)
        finally:
            if tmp.exists():
                shutil.rmtree(tmp)

    def reset_local(self) -> None:
        self.clear_pending()
        if self.active.exists():
            shutil.rmtree(self.active)

    def mark_inventory_accepted(self) -> None:
        generation = self._active_credential_generation()
        self._atomic_json(
            self.inventory_accepted_path,
            {
                "schema": "umec.device-inventory-accepted.v1",
                "credentialGeneration": generation,
            },
            0o600,
        )

    def inventory_accepted(self) -> bool:
        if not self.active.exists():
            return False
        try:
            marker = json.loads(self.inventory_accepted_path.read_text(encoding="utf-8"))
            generation = self._active_credential_generation()
        except (FileNotFoundError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            self._remove_inventory_accepted_marker()
            return False
        valid = (
            isinstance(marker, dict)
            and set(marker) == {"schema", "credentialGeneration"}
            and marker.get("schema") == "umec.device-inventory-accepted.v1"
            and marker.get("credentialGeneration") == generation
        )
        if not valid:
            self._remove_inventory_accepted_marker()
        return valid

    def preserve_active_device_id(self) -> str | None:
        try:
            connection = json.loads((self.active / "connection.json").read_text(encoding="utf-8"))
            device_id = connection["device_id"]
        except FileNotFoundError:
            return self.reenrollment_device_id()
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ValueError("reenrollment_identity_unavailable") from exc
        if not self._valid_device_id(device_id):
            raise ValueError("reenrollment_identity_invalid")
        self._atomic_json(
            self.reenrollment_path,
            {"schema": "umec.device-reenrollment.v1", "deviceId": device_id},
            0o600,
        )
        return device_id

    def reenrollment_device_id(self) -> str | None:
        try:
            payload = json.loads(self.reenrollment_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (TypeError, ValueError, json.JSONDecodeError):
            self._remove_reenrollment_handle()
            return None
        if (
            not isinstance(payload, dict)
            or set(payload) != {"schema", "deviceId"}
            or payload.get("schema") != "umec.device-reenrollment.v1"
            or not self._valid_device_id(payload.get("deviceId"))
        ):
            self._remove_reenrollment_handle()
            return None
        return payload["deviceId"]

    def import_unconfigured_device_id(self, device_id: Any) -> bool:
        if self.active.exists() or self.reenrollment_device_id() is not None:
            return False
        if not isinstance(device_id, str) or re.fullmatch(r"dev-[0-9a-f]{32}", device_id) is None:
            return False
        self._atomic_json(
            self.reenrollment_path,
            {"schema": "umec.device-reenrollment.v1", "deviceId": device_id},
            0o600,
        )
        return True

    def save_decommission(self, pending: PendingDecommission) -> None:
        if not self._valid_decommission(pending):
            raise ValueError("decommission_journal_invalid")
        self._atomic_json(
            self.decommission_path,
            {key: value for key, value in asdict(pending).items() if value is not None},
            0o600,
        )

    def load_decommission(self) -> PendingDecommission | None:
        try:
            raw = json.loads(self.decommission_path.read_text(encoding="utf-8"))
            pending = PendingDecommission(**raw)
        except FileNotFoundError:
            return None
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError("decommission_journal_invalid") from exc
        if not self._valid_decommission(pending):
            raise ValueError("decommission_journal_invalid")
        return pending

    def clear_decommission(self) -> None:
        try:
            self.decommission_path.unlink()
            self._fsync_dir(self.root)
        except FileNotFoundError:
            pass

    @staticmethod
    def _valid_decommission(value: PendingDecommission) -> bool:
        try:
            valid_origin = normalize_origin(value.platform_origin) == value.platform_origin
        except (TypeError, ValueError):
            valid_origin = False
        return (
            isinstance(value.idempotency_key, str)
            and 16 <= len(value.idempotency_key) <= 128
            and all(char.isalnum() or char in "_.:-" for char in value.idempotency_key)
            and valid_origin
            and isinstance(value.expected_generation, int)
            and value.expected_generation >= 1
            and value.state in {"requested", "accepted"}
            and (value.operation_id is None or value.operation_id == value.idempotency_key)
        )

    @staticmethod
    def _valid_device_id(value: Any) -> bool:
        return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.:-]{3,128}", value) is not None

    def _remove_reenrollment_handle(self) -> None:
        try:
            self.reenrollment_path.unlink()
            self._fsync_dir(self.root)
        except FileNotFoundError:
            pass

    def _active_credential_generation(self) -> int:
        connection = json.loads((self.active / "connection.json").read_text(encoding="utf-8"))
        generation = connection.get("credential_generation")
        if not isinstance(generation, int) or generation < 1:
            raise ValueError("active_identity_generation_invalid")
        return generation

    def _remove_inventory_accepted_marker(self) -> None:
        try:
            self.inventory_accepted_path.unlink()
            self._fsync_dir(self.active)
        except FileNotFoundError:
            pass

    def _atomic_json(self, path: Path, value: dict[str, Any], mode: int) -> None:
        self.root.mkdir(parents=True, mode=0o700, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(value, fh, ensure_ascii=False, separators=(",", ":"))
                fh.flush(); os.fsync(fh.fileno())
            os.chmod(name, mode)
            os.replace(name, path)
            self._fsync_dir(path.parent)
        finally:
            try: os.unlink(name)
            except FileNotFoundError: pass

    @staticmethod
    def _write_file(path: Path, data: bytes, mode: int) -> None:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data); fh.flush(); os.fsync(fh.fileno())

    @staticmethod
    def _fsync_dir(path: Path) -> None:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try: os.fsync(fd)
        finally: os.close(fd)
