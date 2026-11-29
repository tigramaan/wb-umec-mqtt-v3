from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import ssl
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import paho.mqtt.client as mqtt
except ImportError as exc:  # pragma: no cover - startup guard
    raise SystemExit("python3-paho-mqtt is required") from exc

from .commands import CommandError, P2dAction, PlatformResponse, parse_platform_payload
from .controller_identity import read_controller_display_name, read_controller_hardware_identity
from .config import DEFAULT_CONFIG_PATH, DEFAULT_SECRET_PATH, AgentConfig, load_config, validate_mtls_file
from .device_lifecycle import DeviceLifecycle
from .homeui_auth import StockHomeUiAuth
from .provisioning import ProvisioningCoordinator
from .provisioning_client import ProvisioningClient
from .provisioning_store import ProvisioningStore
from .self_revocation import SelfRevocationClient, SelfRevocationCoordinator, SelfRevocationError
from .http import UmecHomeUiSocketServer
from .local_wb import SERVICE_DEVICES, WirenBoardSnapshot
from .protocol import (
    MessageIds,
    StateTracker,
    build_error_response,
    build_inventory,
    build_state,
    build_success_response,
)


LOGGER = logging.getLogger("wb-umec-mqtt-v3-agent")
LOCAL_TOPICS = ("/devices/+/controls/#", "/devices/+/meta/#")
INITIAL_SNAPSHOT_SETTLE_SEC = 1.0
INITIAL_INVENTORY_RETRY_SEC = 10.0
MAX_INITIAL_INVENTORY_ATTEMPTS = 6
STATE_DIAGNOSTICS_ENV = "WB_UMEC_STATE_DIAGNOSTICS"
CONFIG_ERROR_EXIT_STATUS = 78
PLATFORM_IDENTITY_REJECTED_REASON_CODES = {4, 5, 134, 135, 142}


@dataclass
class RuntimeState:
    local_connected: bool = False
    platform_connected: bool = False
    local_status: str = "disconnected"
    platform_status: str = "disconnected"
    last_inventory_ts: float = 0.0
    last_state_ts: float = 0.0
    last_state_attempt_ts: float = 0.0
    last_error: str | None = None
    last_error_ts: float = 0.0
    ack_enabled: int = 1
    inventory_dirty: bool = True
    state_dirty: bool = False
    full_state_dirty: bool = True
    inventory_generation: int = 1
    state_generation: int = 0
    full_state_generation: int = 1
    initial_snapshot_not_before: float = 0.0
    initial_snapshot_collecting: bool = False
    last_platform_response: str | None = None
    last_platform_response_ts: float = 0.0
    last_d2p_local_publish: str | None = None
    last_d2p_local_publish_ts: float = 0.0
    last_platform_acceptance: str | None = None
    last_platform_acceptance_ts: float = 0.0
    last_command_ts: float = 0.0
    last_state_mode: int | None = None
    last_state_module_ids: tuple[str, ...] = ()
    pending_requests: OrderedDict[int, "PendingPlatformRequest"] = field(default_factory=OrderedDict)
    initial_inventory_acked: bool = False
    initial_inventory_attempts: int = 0
    local_identity_cleanup_scheduled: bool = False


@dataclass(frozen=True)
class PendingPlatformRequest:
    kind: str
    local_publish_ts: float


class UmecAgentService:
    def __init__(
        self,
        config: AgentConfig,
        *,
        config_path: Path = DEFAULT_CONFIG_PATH,
        secret_path: Path = DEFAULT_SECRET_PATH,
        stock_homeui: StockHomeUiAuth | None = None,
    ) -> None:
        self.config = config
        self.controller_display_name = read_controller_display_name()
        self.config_path = config_path
        self.secret_path = secret_path
        self.snapshot = WirenBoardSnapshot(
            ignored_devices=config.ignored_devices,
            include_virtual_devices=config.include_virtual_devices,
            service_devices=config.service_devices,
            max_modules=config.max_modules,
            max_controls_per_module=config.max_controls_per_module,
        )
        self.state = RuntimeState()
        self.tracker = StateTracker()
        self.ids = MessageIds(int(time.time()))
        self.state_diagnostics_enabled = os.environ.get(STATE_DIAGNOSTICS_ENV) == "1"
        self.lock = threading.RLock()
        self.publish_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.config_lock = threading.RLock()
        self.provisioning_store = ProvisioningStore(Path("/var/lib/wb-umec-mqtt-v3-agent/provisioning"))
        if not config.platform.provisioned:
            self.provisioning_store.import_unconfigured_device_id(config.platform.device_id)
        self.state.initial_inventory_acked = self.provisioning_store.inventory_accepted()
        self.provisioning = ProvisioningCoordinator(
            self.provisioning_store,
            ProvisioningClient(),
            hardware_identity_provider=read_controller_hardware_identity,
        )
        self.self_revocation = SelfRevocationCoordinator(self.provisioning_store, SelfRevocationClient())
        self.device_lifecycle = DeviceLifecycle(
            provisioning=self.provisioning,
            store=self.provisioning_store,
            self_revocation=self.self_revocation,
            config_provider=lambda: self.config,
            config_path=config_path,
            secret_path=secret_path,
            status_provider=self.runtime_status,
            config_updated=lambda updated: setattr(self, "config", updated),
            restart_requested=self.stop,
            config_lock=self.config_lock,
        )
        self.provisioning.installed = self.device_lifecycle.activate_installed_identity
        try:
            self.device_lifecycle.recover_pending_decommission()
        except (SelfRevocationError, ValueError) as exc:
            LOGGER.warning(
                "pending self-revocation recovery deferred code=%s",
                getattr(exc, "code", "decommission_journal_invalid"),
            )
        self._running = False
        self.local_client = self._create_mqtt_client(f"umec-local-{self.config.platform.device_id}")
        self.platform_client = self._create_platform_client(self.config)
        self._platform_loop_started = False
        self._configure_clients()
        self.http_server = UmecHomeUiSocketServer(
            config=self.config,
            config_path=config_path,
            secret_path=secret_path,
            status_provider=self.runtime_status,
            modules_provider=self.module_summaries,
            controls_provider=self.control_summaries,
            config_updated=self._config_updated,
            device_lifecycle=self.device_lifecycle,
            stock_homeui=stock_homeui,
            lock=self.config_lock,
        )
        self.device_lifecycle.config_updated = self._lifecycle_config_updated

    def run(self) -> None:
        self._running = True
        self._connect_clients()
        self.http_server.start()
        self.local_client.loop_start()
        if self.config.platform.provisioned:
            self.platform_client.loop_start()
            self._platform_loop_started = True
        LOGGER.info("UMEC MQTT v3 agent started for %s/%s", self.config.platform.tenant, self.config.platform.device_id)
        try:
            while not self.stop_event.is_set():
                self._publish_due_messages()
                self.stop_event.wait(1.0)
        finally:
            self._running = False
            self.http_server.stop()
            self.local_client.loop_stop()
            if self._platform_loop_started:
                self.platform_client.loop_stop()
                self._platform_loop_started = False
            self.local_client.disconnect()
            self.platform_client.disconnect()

    def stop(self) -> None:
        self.stop_event.set()

    def _configure_clients(self) -> None:
        self.local_client.on_connect = self._on_local_connect
        self.local_client.on_disconnect = self._on_local_disconnect
        self.local_client.on_message = self._on_local_message
        if self.config.local_mqtt.username:
            self.local_client.username_pw_set(
                self.config.local_mqtt.username,
                self.config.local_mqtt.password,
            )
        self._configure_platform_client(self.platform_client)

    def _configure_platform_client(self, client: mqtt.Client, config: AgentConfig | None = None) -> None:
        config = config or self.config
        platform = config.platform
        client.on_connect = self._on_platform_connect
        client.on_disconnect = self._on_platform_disconnect
        client.on_message = self._on_platform_message
        if platform.username:
            client.username_pw_set(
                platform.username,
                platform.password,
            )
        if platform.tls:
            if platform.provisioned and (platform.insecure_tls or platform.transport != "tcp" or not platform.mtls_configured):
                raise ValueError("provisioned identity requires verified mTLS over MQTT TCP")
            if platform.client_cert_file:
                validate_mtls_file(platform.client_cert_file, "platform.client_cert_file")
                validate_mtls_file(platform.client_key_file or "", "platform.client_key_file")
            if platform.client_key_password:
                ca_file = self._effective_platform_ca_file(platform)
                if ca_file and not Path(ca_file).exists():
                    if platform.provisioned:
                        raise FileNotFoundError(ca_file)
                    LOGGER.warning(
                        "platform MQTT CA file is unavailable; using system trust store while unprovisioned: %s",
                        ca_file,
                    )
                    ca_file = None
                tls_set_context = getattr(client, "tls_set_context", None)
                if tls_set_context is None:
                    raise ValueError(
                        "platform.client_key_password requires Paho tls_set_context support"
                    )
                context = ssl.create_default_context(cafile=ca_file)
                context.minimum_version = ssl.TLSVersion.TLSv1_2
                if platform.insecure_tls:
                    context.check_hostname = False
                    context.verify_mode = ssl.CERT_NONE
                context.load_cert_chain(
                    certfile=platform.client_cert_file or "",
                    keyfile=platform.client_key_file,
                    password=platform.client_key_password,
                )
                tls_set_context(context)
            else:
                ca_file = self._effective_platform_ca_file(platform)
                if ca_file and not Path(ca_file).exists():
                    if platform.provisioned:
                        raise FileNotFoundError(ca_file)
                    LOGGER.warning(
                        "platform MQTT CA file is unavailable; using system trust store while unprovisioned: %s",
                        ca_file,
                    )
                    ca_file = None
                # Paho 1.5.1 has no keyfile_password parameter. Omitting it is
                # required even when its value would otherwise be None.
                client.tls_set(
                    ca_certs=ca_file,
                    certfile=platform.client_cert_file,
                    keyfile=platform.client_key_file,
                    cert_reqs=ssl.CERT_NONE if platform.insecure_tls else ssl.CERT_REQUIRED,
                    tls_version=ssl.PROTOCOL_TLS_CLIENT if platform.provisioned else ssl.PROTOCOL_TLS,
                )
            client.tls_insecure_set(platform.insecure_tls)
        if platform.transport == "websocket":
            client.ws_set_options(path=platform.websocket_path)

    def _effective_platform_ca_file(self, platform) -> str | None:
        ca_file = platform.ca_file
        if not (platform.provisioned and ca_file):
            return ca_file
        ca_path = Path(ca_file)
        if ca_path.name == "ca-certificate.pem" and "provisioning/active" in ca_path.as_posix():
            LOGGER.warning(
                "provisioned MQTT profile uses public platform TLS; ignoring provisioning CA for server trust"
            )
            return None
        return ca_file

    def _connect_clients(self) -> None:
        with self.lock:
            self.state.local_status = "connecting"
            self.state.platform_status = "connecting" if self.config.platform.provisioned else "disconnected"
        self.local_client.connect_async(self.config.local_mqtt.host, self.config.local_mqtt.port, keepalive=30)
        if self.config.platform.provisioned:
            self.platform_client.connect_async(self.config.platform.host, self.config.platform.port, keepalive=60)

    def _create_mqtt_client(self, client_id: str) -> mqtt.Client:
        callback_api_version = getattr(getattr(mqtt, "CallbackAPIVersion", None), "VERSION2", None)
        if callback_api_version is None:
            return mqtt.Client(client_id=client_id)
        return mqtt.Client(callback_api_version=callback_api_version, client_id=client_id)

    def _create_platform_client(self, config: AgentConfig) -> mqtt.Client:
        protocol = mqtt.MQTTv5 if config.platform.protocol_version == "5.0" else mqtt.MQTTv311
        kwargs = {
            "client_id": config.platform.device_id,
            "protocol": protocol,
            "transport": "websockets" if config.platform.transport == "websocket" else "tcp",
        }
        callback_api_version = getattr(getattr(mqtt, "CallbackAPIVersion", None), "VERSION2", None)
        if callback_api_version is not None:
            kwargs["callback_api_version"] = callback_api_version
        return mqtt.Client(**kwargs)

    def _on_local_connect(
        self,
        client: mqtt.Client,
        _userdata: Any,
        _flags: Any,
        reason_code: mqtt.ReasonCode,
        _properties: Any = None,
    ) -> None:
        rc = self._mqtt_reason_code_value(reason_code)
        with self.lock:
            was_connected = self.state.local_connected
            self.state.local_connected = rc == 0
            self.state.local_status = "connected" if rc == 0 else "disconnected"
            if self.state.local_connected != was_connected:
                self._mark_state_dirty_locked()
            if rc == 0 and self.state.last_state_ts == 0:
                self.state.initial_snapshot_collecting = True
                self.state.initial_snapshot_not_before = time.monotonic() + INITIAL_SNAPSHOT_SETTLE_SEC
        if rc != 0:
            self._record_error(f"local MQTT connect failed rc={rc}")
            return
        for topic in LOCAL_TOPICS:
            client.subscribe(topic, qos=0)

    def _on_local_disconnect(
        self,
        _client: mqtt.Client,
        _userdata: Any,
        *args: Any,
    ) -> None:
        reason_code = args[0] if len(args) == 1 else args[1]
        rc = self._mqtt_reason_code_value(reason_code)
        with self.lock:
            was_connected = self.state.local_connected
            self.state.local_connected = False
            self.state.local_status = "disconnected"
            if was_connected:
                self._mark_state_dirty_locked()
        if rc != 0:
            self._record_error(f"local MQTT disconnected rc={rc}")

    def _on_local_message(self, _client: mqtt.Client, _userdata: Any, msg: mqtt.MQTTMessage) -> None:
        try:
            with self.lock:
                changed = self.snapshot.update_topic(
                    msg.topic,
                    msg.payload,
                    retain=bool(getattr(msg, "retain", False)),
                )
                if self.snapshot.inventory_dirty:
                    self.state.inventory_dirty = True
                if changed:
                    self._mark_state_dirty_locked()
                if (
                    bool(getattr(msg, "retain", False))
                    and self.state.initial_snapshot_collecting
                    and self.state.full_state_dirty
                    and self.state.last_state_ts == 0
                ):
                    self.state.initial_snapshot_not_before = time.monotonic() + INITIAL_SNAPSHOT_SETTLE_SEC
        except Exception as exc:  # noqa: BLE001
            self._record_error(f"local topic parse failed: {exc}")

    def _on_platform_connect(
        self,
        client: mqtt.Client,
        _userdata: Any,
        _flags: Any,
        reason_code: mqtt.ReasonCode,
        _properties: Any = None,
    ) -> None:
        rc = self._mqtt_reason_code_value(reason_code)
        with self.lock:
            was_connected = self.state.platform_connected
            self.state.platform_connected = rc == 0
            self.state.platform_status = "connected" if rc == 0 else "disconnected"
        if rc != 0:
            if self._schedule_provisioned_identity_cleanup(rc):
                self._record_error(f"provisioned platform identity rejected rc={rc}; local identity cleanup scheduled")
            else:
                self._record_error(f"platform MQTT connect failed rc={rc}")
            return
        if was_connected:
            return
        client.subscribe(self.config.p2d_topic, qos=1)
        with self.lock:
            if not self.state.initial_inventory_acked:
                self.state.initial_inventory_attempts = 0
            self._mark_inventory_dirty_locked()
            self._mark_state_dirty_locked(full=True)
        self._publish_due_messages(force_resync=True)

    def _on_platform_disconnect(
        self,
        _client: mqtt.Client,
        _userdata: Any,
        *args: Any,
    ) -> None:
        reason_code = args[0] if len(args) == 1 else args[1]
        rc = self._mqtt_reason_code_value(reason_code)
        with self.lock:
            self.state.platform_connected = False
            self.state.platform_status = "disconnected"
        if rc != 0:
            self._record_error(f"platform MQTT disconnected rc={rc}")

    def _on_platform_message(self, _client: mqtt.Client, _userdata: Any, msg: mqtt.MQTTMessage) -> None:
        request_id: int | None = None
        should_ack = False
        try:
            with self.lock:
                ack_enabled = self.state.ack_enabled
            parsed = parse_platform_payload(
                msg.payload,
                ack_enabled=ack_enabled,
                max_payload_bytes=self.config.max_payload_bytes,
                max_entries=self.config.max_p2d_entries,
            )
            if isinstance(parsed, PlatformResponse):
                self._handle_platform_response(parsed)
                return
            action = parsed
            request_id = action.request_id
            should_ack = bool(ack_enabled and request_id is not None)
            self._apply_action(action)
            if should_ack:
                self._publish_p2d_ack(build_success_response(request_id))
        except CommandError as exc:
            self._record_error(exc.message)
            request_id = request_id if request_id is not None else exc.request_id
            if request_id is not None and (should_ack or self.state.ack_enabled):
                self._publish_p2d_ack(build_error_response(request_id, exc.code, exc.message))
        except Exception as exc:  # noqa: BLE001
            self._record_error(f"platform message failed: {exc}")
            if request_id is not None and (should_ack or self.state.ack_enabled):
                self._publish_p2d_ack(build_error_response(request_id, -32050, "Internal device error"))

    def _handle_platform_response(self, response: PlatformResponse) -> None:
        missing = False
        with self.lock:
            self._expire_pending_requests_locked(time.time())
            pending = self.state.pending_requests.pop(response.response_id, None)
            missing = pending is None
            status = "matched" if pending else "unmatched"
            self.state.last_platform_response = f"{status}:{response.response_id}"
            self.state.last_platform_response_ts = time.time()
            if pending is not None:
                acceptance = self._platform_acceptance(response)
                self.state.last_platform_acceptance = f"{acceptance}:{pending.kind}"
                self.state.last_platform_acceptance_ts = self.state.last_platform_response_ts
            if pending is not None and pending.kind == "inventory" and self._platform_acceptance(response) == "accepted":
                self.device_lifecycle.mark_connected()
                self.state.initial_inventory_acked = True
        if missing:
            self._record_error(f"unmatched platform response id={response.response_id}")

    def _apply_action(self, action: P2dAction) -> None:
        if action.writes:
            self._apply_writes(action)
            with self.lock:
                self.state.last_command_ts = time.time()
        if action.ack_enabled is not None:
            with self.lock:
                self.state.ack_enabled = action.ack_enabled

    def _apply_writes(self, action: P2dAction) -> None:
        with self.lock:
            local_connected = self.state.local_connected
        if not local_connected:
            raise CommandError(-32050, "local MQTT not connected")
        with self.lock:
            command_map = self.snapshot.command_map(self.config.module_policy, self.config.control_policy)
        publish_plan: list[tuple[str, str]] = []
        for write in action.writes:
            if write.module_id is None:
                raise CommandError(-32602, f"unsupported root target: {write.code}")
            target = command_map.get((write.module_id, write.code))
            if target is None:
                raise CommandError(-32602, f"unsupported command target: {write.module_id}/{write.code}")
            device_id, control_id, kind = target
            if kind != write.kind:
                raise CommandError(-32602, f"unsupported {write.kind} target: {write.module_id}/{write.code}")
            if write.kind == "command" and write.args:
                raise CommandError(-32602, f"unsupported command args: {write.module_id}/{write.code}")
            publish_plan.append((f"/devices/{device_id}/controls/{control_id}/on", write.value))
        for topic, value in publish_plan:
            info = self.local_client.publish(topic, payload=value, qos=1, retain=False)
            self._check_publish_info(info, "local command")

    def _publish_due_messages(self, *, force_resync: bool = False) -> None:
        with self.publish_lock:
            now = time.time()
            with self.lock:
                if not self.state.platform_connected:
                    return
                full_state_due = force_resync or self.state.full_state_dirty
                if (
                    full_state_due
                    and self.state.last_state_ts == 0
                    and (
                        not self.state.local_connected
                        or (
                            self.state.initial_snapshot_collecting
                            and time.monotonic() < self.state.initial_snapshot_not_before
                        )
                    )
                ):
                    return
                inventory_due = (
                    force_resync
                    or self.state.inventory_dirty
                    or self.snapshot.inventory_dirty
                    or (
                        self.config.platform.provisioned
                        and not self.state.initial_inventory_acked
                        and self.state.initial_inventory_attempts < MAX_INITIAL_INVENTORY_ATTEMPTS
                        and now - self.state.last_inventory_ts >= INITIAL_INVENTORY_RETRY_SEC
                    )
                    or now - self.state.last_inventory_ts >= self.config.inventory_interval_sec
                )
                heartbeat_due = self.tracker.heartbeat_due(self.config, self.snapshot, now)
                numeric_coalescing_due = self.tracker.numeric_coalescing_due(self.config, self.snapshot, now)
                state_due = (
                    full_state_due
                    or self.state.state_dirty
                    or heartbeat_due
                    or numeric_coalescing_due
                    or now - self.state.last_state_attempt_ts >= self.config.state_interval_sec
                )
                if self.config.platform.provisioned and not self.state.initial_inventory_acked:
                    state_due = False
                scheduling_reasons = []
                if force_resync:
                    scheduling_reasons.append("force_resync")
                if self.state.full_state_dirty:
                    scheduling_reasons.append("full_state_dirty")
                if self.state.state_dirty:
                    scheduling_reasons.append("state_dirty")
                if heartbeat_due:
                    scheduling_reasons.append("control_heartbeat")
                if numeric_coalescing_due:
                    scheduling_reasons.append("numeric_coalescing_due")
                if now - self.state.last_state_attempt_ts >= self.config.state_interval_sec:
                    scheduling_reasons.append("state_interval")
            if inventory_due and self._publish_inventory():
                state_due = True
                full_state_due = True
                scheduling_reasons.append("inventory_published")
                with self.lock:
                    self._mark_state_dirty_locked(full=True)
            if state_due:
                self._publish_state(
                    mode=1 if full_state_due else 0,
                    scheduling_reasons=tuple(scheduling_reasons),
                )

    def _publish_inventory(self) -> bool:
        with self.lock:
            inventory_generation = self.state.inventory_generation
            snapshot_revision = self.snapshot.inventory_revision
            ack_enabled = self._d2p_ack_enabled_locked()
            message_id = self.ids.next() if ack_enabled else None
            message = build_inventory(
                self.config,
                self.snapshot,
                message_id=message_id,
                ack_enabled=ack_enabled,
                controller_display_name=self.controller_display_name,
            )
        if not self._publish_d2p(message, kind="inventory"):
            return False
        with self.lock:
            self.state.last_inventory_ts = time.time()
            if self.config.platform.provisioned and not self.state.initial_inventory_acked:
                self.state.initial_inventory_attempts += 1
            if (
                self.state.inventory_generation == inventory_generation
                and self.snapshot.inventory_revision == snapshot_revision
            ):
                self.state.inventory_dirty = False
                self.snapshot.mark_inventory_clean()
        return True

    def _publish_state(self, mode: int, *, scheduling_reasons: tuple[str, ...] = ("direct",)) -> bool:
        with self.lock:
            state_generation = self.state.state_generation
            full_state_generation = self.state.full_state_generation
            d2p_ack_enabled = self._d2p_ack_enabled_locked()
            message_id = self.ids.next() if d2p_ack_enabled else None
            candidate_tracker = self.tracker.clone()
            message = build_state(
                self.config,
                self.snapshot,
                message_id=message_id,
                mode=mode,
                tracker=candidate_tracker,
                root_online=1 if self.state.local_connected else 0,
            )
            diagnostic = self._state_diagnostic_locked(message, mode, scheduling_reasons)
        state_params = message["params"]
        if mode == 0 and set(state_params["device"]) == {"id"} and not state_params["modules"]:
            with self.lock:
                self.tracker = candidate_tracker
                self.state.last_state_attempt_ts = time.time()
                if self.state.state_generation == state_generation:
                    self.state.state_dirty = False
            self._log_state_diagnostic(diagnostic, cursor_decision="commit_empty_delta")
            return True
        if not self._publish_d2p(message, kind="state"):
            self._log_state_diagnostic(diagnostic, cursor_decision="defer_publish_failure")
            return False
        module_ids = tuple(module["id"] for module in message["params"]["modules"])
        with self.lock:
            self.tracker = candidate_tracker
            self.state.last_state_ts = time.time()
            self.state.last_state_attempt_ts = self.state.last_state_ts
            self.state.last_state_mode = mode
            self.state.last_state_module_ids = module_ids
            self.state.initial_snapshot_collecting = False
            if self.state.state_generation == state_generation:
                self.state.state_dirty = False
            if mode == 1 and self.state.full_state_generation == full_state_generation:
                self.state.full_state_dirty = False
        self._log_state_diagnostic(diagnostic, cursor_decision="commit_after_publish")
        LOGGER.info(
            "d2p state published mode=%d module_count=%d module_ids=%s",
            mode,
            len(module_ids),
            json.dumps(module_ids, ensure_ascii=True, separators=(",", ":")),
        )
        return True

    def _d2p_ack_enabled_locked(self) -> int:
        # The password/WSS compatibility profile currently used by manually
        # configured controllers does not guarantee platform JSON-RPC responses
        # for telemetry requests. Keep P2D command ACKs independent and only
        # create D2P pending state for managed Device Flow identities where the
        # first inventory ACK is part of the provisioning contract.
        return 1 if self.config.platform.provisioned else 0

    def _state_diagnostic_locked(
        self,
        message: dict[str, Any],
        mode: int,
        scheduling_reasons: tuple[str, ...],
    ) -> dict[str, Any] | None:
        if not self.state_diagnostics_enabled:
            return None
        discovered = self.snapshot.discovered_devices()
        published = self.snapshot.module_devices(self.config.module_policy)
        # This round-trip observes the IDs in the exact JSON representation used
        # by _publish_d2p without retaining or logging the payload itself.
        serialized = json.loads(json.dumps(message, ensure_ascii=False, separators=(",", ":")))
        serialized_ids = [module["id"] for module in serialized["params"]["modules"]]
        root_online = self.state.local_connected
        module_online_count = sum(1 for module in published if root_online and module.online)
        module_error_count = sum(
            1
            for module in published
            if module.active_errors or any(control.active_errors for control in module.controls.values())
        )
        if mode == 1:
            delta_decision = "reset_full_snapshot"
        elif serialized_ids:
            delta_decision = "emit_changed_only"
        else:
            delta_decision = "suppress_unchanged"
        return {
            "scheduling_reasons": list(scheduling_reasons),
            "state_mode": mode,
            "discovered_module_count": len(discovered),
            "discovered_module_ids": [module.id for module in discovered],
            "published_module_count": len(published),
            "published_module_ids": [module.id for module in published],
            "serialized_module_count": len(serialized_ids),
            "serialized_module_ids": serialized_ids,
            "module_online_count": module_online_count,
            "module_error_count": module_error_count,
            "delta_tracker_decision": delta_decision,
        }

    def _log_state_diagnostic(self, diagnostic: dict[str, Any] | None, *, cursor_decision: str) -> None:
        if diagnostic is None:
            return
        record = dict(diagnostic)
        record["cursor_decision"] = cursor_decision
        LOGGER.info(
            "state diagnostic %s",
            json.dumps(record, ensure_ascii=True, separators=(",", ":")),
        )

    def _publish_d2p(self, message: dict[str, Any], *, kind: str) -> bool:
        with self.lock:
            if not self.state.platform_connected:
                return False
        payload = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
        info = self.platform_client.publish(self.config.d2p_topic, payload=payload, qos=1, retain=False)
        if not self._check_publish_info(info, f"d2p {kind}", transient_no_conn=True):
            return False
        published_at = time.time()
        with self.lock:
            self.state.last_d2p_local_publish = f"local_accepted:{kind}"
            self.state.last_d2p_local_publish_ts = published_at
        request_id = message.get("id")
        if isinstance(request_id, int):
            with self.lock:
                self._expire_pending_requests_locked(published_at)
                self.state.pending_requests[request_id] = PendingPlatformRequest(kind, published_at)
                while len(self.state.pending_requests) > self.config.max_pending_requests:
                    dropped_id, _pending = self.state.pending_requests.popitem(last=False)
                    self._record_error(f"dropped pending platform request id={dropped_id}")
        return True

    def _expire_pending_requests_locked(self, now: float) -> None:
        timeout = self.config.platform_response_timeout_sec
        while self.state.pending_requests:
            request_id, pending = next(iter(self.state.pending_requests.items()))
            if now - pending.local_publish_ts < timeout:
                return
            self.state.pending_requests.popitem(last=False)
            self.state.last_platform_acceptance = f"timeout:{pending.kind}"
            self.state.last_platform_acceptance_ts = now
            self._record_error(f"platform response timed out id={request_id} kind={pending.kind}")

    @staticmethod
    def _platform_acceptance(response: PlatformResponse) -> str:
        if response.error is not None:
            return "rejected"
        accepted = response.result.get("accepted") if response.result else None
        return "accepted" if type(accepted) is int and accepted == 1 else "response_received"

    def _publish_p2d_ack(self, message: dict[str, Any]) -> bool:
        with self.lock:
            if not self.state.platform_connected:
                return False
        payload = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
        info = self.platform_client.publish(self.config.d2p_topic, payload=payload, qos=1, retain=False)
        return self._check_publish_info(info, "p2d ack", transient_no_conn=True)

    def _check_publish_info(self, info: Any, label: str, *, transient_no_conn: bool = False) -> bool:
        rc = getattr(info, "rc", None)
        success = getattr(mqtt, "MQTT_ERR_SUCCESS", 0)
        no_conn = getattr(mqtt, "MQTT_ERR_NO_CONN", 4)
        if transient_no_conn and rc == no_conn:
            with self.lock:
                self.state.platform_connected = False
                self.state.platform_status = "connecting"
            self._record_error(f"{label} publish deferred: MQTT not connected rc={rc}")
            return False
        if rc not in (None, success):
            raise CommandError(-32050, f"{label} publish failed rc={rc}")
        return True

    def _mqtt_reason_code_value(self, reason_code: Any) -> int:
        value = getattr(reason_code, "value", reason_code)
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0 if reason_code == 0 else 1

    def _schedule_provisioned_identity_cleanup(self, rc: int) -> bool:
        if rc not in PLATFORM_IDENTITY_REJECTED_REASON_CODES:
            return False
        with self.lock:
            if not self.config.platform.provisioned:
                return False
            if self.state.local_identity_cleanup_scheduled:
                return True
            self.state.local_identity_cleanup_scheduled = True
        self._start_provisioned_identity_cleanup_thread(rc)
        return True

    def _start_provisioned_identity_cleanup_thread(self, rc: int) -> None:
        thread = threading.Thread(
            target=self._run_provisioned_identity_cleanup,
            args=(rc,),
            name="umec-platform-identity-cleanup",
            daemon=True,
        )
        thread.start()

    def _run_provisioned_identity_cleanup(self, rc: int) -> None:
        try:
            self.device_lifecycle.discard_revoked_identity()
            LOGGER.info("local provisioned identity reset after platform MQTT auth rejection rc=%s", rc)
        except Exception as exc:  # noqa: BLE001
            self._record_error(f"local identity cleanup failed after platform MQTT auth rejection rc={rc}: {exc}")
        finally:
            with self.lock:
                self.state.local_identity_cleanup_scheduled = False

    def _record_error(self, message: str) -> None:
        with self.lock:
            self.state.last_error = self._redact_runtime_text(message)
            self.state.last_error_ts = time.time()
        LOGGER.warning("%s", self._redact_runtime_text(message))

    def runtime_status(self) -> dict[str, Any]:
        with self.lock:
            self._expire_pending_requests_locked(time.time())
            return {
                "localMqttConnected": self.state.local_connected,
                "platformMqttConnected": self.state.platform_connected,
                "localMqttStatus": self.state.local_status,
                "platformMqttStatus": self.state.platform_status,
                "rootOnline": self.state.local_connected,
                "ackMode": self.state.ack_enabled,
                "d2pAckMode": self._d2p_ack_enabled_locked(),
                "lastInventoryTs": self.state.last_inventory_ts or None,
                "lastStateTs": self.state.last_state_ts or None,
                "lastStateMode": self.state.last_state_mode,
                "lastStateModuleCount": len(self.state.last_state_module_ids),
                "lastStateModuleIds": list(self.state.last_state_module_ids),
                "lastPlatformResponse": self.state.last_platform_response,
                "lastPlatformResponseTs": self.state.last_platform_response_ts or None,
                "lastD2pLocalPublish": self.state.last_d2p_local_publish,
                "lastD2pLocalPublishTs": self.state.last_d2p_local_publish_ts or None,
                "lastPlatformAcceptance": self.state.last_platform_acceptance,
                "lastPlatformAcceptanceTs": self.state.last_platform_acceptance_ts or None,
                "lastCommandTs": self.state.last_command_ts or None,
                "pendingRequestCount": len(self.state.pending_requests),
                "moduleCount": len(self.snapshot.module_devices(self.config.module_policy)),
                "discoveredModuleCount": len(self.snapshot.discovered_devices()),
                "lastError": self.state.last_error,
                "lastErrorTs": self.state.last_error_ts or None,
            }

    def module_summaries(self) -> list[dict[str, Any]]:
        with self.lock:
            return self.snapshot.module_summaries(self.config.module_policy)

    def control_summaries(self, device_id: str) -> dict[str, Any]:
        with self.lock:
            return self.snapshot.control_summaries(
                device_id,
                self.config.control_policy,
                self.config.module_policy,
            )

    def _config_updated(self, config: AgentConfig) -> None:
        old_platform_client: mqtt.Client | None = None
        new_platform_client: mqtt.Client | None = None
        connection_changed = config.platform != self.config.platform
        if connection_changed:
            try:
                new_platform_client = self._create_platform_client(config)
                self._configure_platform_client(new_platform_client, config)
            except (OSError, TypeError, ValueError, ssl.SSLError) as exc:
                self._record_error(f"platform MQTT configuration rejected: {exc}")
                return
        with self.lock:
            policy_changed = (
                config.module_policy != self.config.module_policy
                or config.control_policy != self.config.control_policy
            )
            self.config = config
            self.snapshot.ignored_devices = set(config.ignored_devices)
            self.snapshot.include_virtual_devices = config.include_virtual_devices
            self.snapshot.service_devices = set(SERVICE_DEVICES).union(config.service_devices)
            self.snapshot.max_modules = config.max_modules
            self.snapshot.max_controls_per_module = config.max_controls_per_module
            if policy_changed:
                self.tracker.reset()
            self._mark_inventory_dirty_locked()
            self._mark_state_dirty_locked(full=True)
            if connection_changed:
                old_platform_client = self.platform_client
                self.platform_client = new_platform_client
                self.state.platform_connected = False
                self.state.platform_status = (
                    "connecting" if self._running and config.platform.provisioned else "disconnected"
                )
                self.state.pending_requests.clear()
                self.state.initial_inventory_acked = False
                self.state.initial_inventory_attempts = 0
                new_platform_client = self.platform_client
        if new_platform_client is not None:
            if old_platform_client is not None:
                if self._platform_loop_started:
                    old_platform_client.loop_stop()
                    self._platform_loop_started = False
                old_platform_client.disconnect()
            if self._running and config.platform.provisioned:
                new_platform_client.connect_async(config.platform.host, config.platform.port, keepalive=60)
                new_platform_client.loop_start()
                self._platform_loop_started = True

    def _lifecycle_config_updated(self, config: AgentConfig) -> None:
        self._config_updated(config)
        self.http_server.replace_config(config)

    def _mark_inventory_dirty_locked(self) -> None:
        self.state.inventory_dirty = True
        self.state.inventory_generation += 1

    def _mark_state_dirty_locked(self, *, full: bool = False) -> None:
        self.state.state_dirty = True
        self.state.state_generation += 1
        if full:
            self.state.full_state_dirty = True
            self.state.full_state_generation += 1

    def _redact_runtime_text(self, text: str) -> str:
        redacted = text
        for secret in (
            self.config.platform.password,
            self.config.platform.client_key_password,
            self.config.local_mqtt.password,
        ):
            if secret:
                redacted = redacted.replace(secret, "***")
        return redacted


def main() -> int:
    parser = argparse.ArgumentParser(description="Run UMEC MQTT v3 WirenBoard agent")
    parser.add_argument("--config", default=None, help="Path to public JSON config")
    parser.add_argument("--secret", default=None, help="Path to secret JSON config")
    parser.add_argument("--log-level", default="INFO")
    parser.add_argument("--stock-homeui", action="store_true", help="Authorize through the stock Wiren Board HomeUI backend")
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, str(args.log_level).upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    config_path = Path(args.config) if args.config else DEFAULT_CONFIG_PATH
    secret_path = Path(args.secret) if args.secret else DEFAULT_SECRET_PATH
    try:
        config = load_config(config_path, secret_path)
        stock_homeui = StockHomeUiAuth.for_nginx() if args.stock_homeui and config.web.enabled else None
        service = UmecAgentService(config, config_path=config_path, secret_path=secret_path, stock_homeui=stock_homeui)
    except (OSError, TypeError, ValueError, ssl.SSLError) as exc:
        LOGGER.error("configuration/client startup failed: %s", exc)
        return CONFIG_ERROR_EXIT_STATUS
    signal.signal(signal.SIGTERM, lambda _signum, _frame: service.stop())
    signal.signal(signal.SIGINT, lambda _signum, _frame: service.stop())
    service.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
