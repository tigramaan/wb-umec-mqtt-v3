from __future__ import annotations

import argparse
import json
import logging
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
from .config import DEFAULT_CONFIG_PATH, DEFAULT_SECRET_PATH, AgentConfig, load_config
from .http import DEFAULT_WEB_ROOT, UmecHttpServer
from .local_wb import WirenBoardSnapshot
from .protocol import (
    MessageIds,
    StateTracker,
    build_error_response,
    build_inventory,
    build_state,
    build_success_response,
)


LOGGER = logging.getLogger("umec-agent")
LOCAL_TOPICS = ("/devices/+/controls/#", "/devices/+/meta/#")


@dataclass
class RuntimeState:
    local_connected: bool = False
    platform_connected: bool = False
    last_inventory_ts: float = 0.0
    last_state_ts: float = 0.0
    last_error: str | None = None
    last_error_ts: float = 0.0
    ack_enabled: int = 1
    inventory_dirty: bool = True
    state_dirty: bool = False
    last_platform_response: str | None = None
    last_platform_response_ts: float = 0.0
    last_command_ts: float = 0.0
    pending_requests: OrderedDict[int, str] = field(default_factory=OrderedDict)


class UmecAgentService:
    def __init__(
        self,
        config: AgentConfig,
        *,
        config_path: Path = DEFAULT_CONFIG_PATH,
        secret_path: Path = DEFAULT_SECRET_PATH,
        web_root: Path = DEFAULT_WEB_ROOT,
    ) -> None:
        self.config = config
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
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.local_client = mqtt.Client(client_id=f"umec-local-{config.platform.device_id}")
        self.platform_client = mqtt.Client(client_id=config.platform.device_id)
        self._configure_clients()
        self.http_server = UmecHttpServer(
            config=config,
            config_path=config_path,
            secret_path=secret_path,
            status_provider=self.runtime_status,
            config_updated=self._set_config_reference,
            web_root=web_root,
        )

    def run(self) -> None:
        self._connect_clients()
        self.http_server.start()
        self.local_client.loop_start()
        self.platform_client.loop_start()
        LOGGER.info("UMEC agent started for %s/%s", self.config.platform.tenant, self.config.platform.device_id)
        try:
            while not self.stop_event.is_set():
                self._publish_due_messages()
                self.stop_event.wait(1.0)
        finally:
            self.http_server.stop()
            self.local_client.loop_stop()
            self.platform_client.loop_stop()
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

        self.platform_client.on_connect = self._on_platform_connect
        self.platform_client.on_disconnect = self._on_platform_disconnect
        self.platform_client.on_message = self._on_platform_message
        if self.config.platform.username:
            self.platform_client.username_pw_set(
                self.config.platform.username,
                self.config.platform.password,
            )
        if self.config.platform.tls:
            self.platform_client.tls_set(
                ca_certs=self.config.platform.ca_file,
                cert_reqs=ssl.CERT_NONE if self.config.platform.insecure_tls else ssl.CERT_REQUIRED,
            )
            self.platform_client.tls_insecure_set(self.config.platform.insecure_tls)

    def _connect_clients(self) -> None:
        self.local_client.connect_async(self.config.local_mqtt.host, self.config.local_mqtt.port, keepalive=30)
        self.platform_client.connect_async(self.config.platform.host, self.config.platform.port, keepalive=60)

    def _on_local_connect(self, client: mqtt.Client, _userdata: Any, _flags: dict[str, Any], rc: int) -> None:
        with self.lock:
            self.state.local_connected = rc == 0
            self.state.state_dirty = True
        if rc != 0:
            self._record_error(f"local MQTT connect failed rc={rc}")
            return
        for topic in LOCAL_TOPICS:
            client.subscribe(topic, qos=0)

    def _on_local_disconnect(self, _client: mqtt.Client, _userdata: Any, rc: int) -> None:
        with self.lock:
            self.state.local_connected = False
            self.state.state_dirty = True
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
                self.state.inventory_dirty = self.state.inventory_dirty or self.snapshot.inventory_dirty
                self.state.state_dirty = self.state.state_dirty or changed
        except Exception as exc:  # noqa: BLE001
            self._record_error(f"local topic parse failed: {exc}")

    def _on_platform_connect(self, client: mqtt.Client, _userdata: Any, _flags: dict[str, Any], rc: int) -> None:
        with self.lock:
            self.state.platform_connected = rc == 0
        if rc != 0:
            self._record_error(f"platform MQTT connect failed rc={rc}")
            return
        client.subscribe(self.config.p2d_topic, qos=1)
        self._publish_inventory()
        self._publish_state(mode=1)

    def _on_platform_disconnect(self, _client: mqtt.Client, _userdata: Any, rc: int) -> None:
        with self.lock:
            self.state.platform_connected = False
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
            kind = self.state.pending_requests.pop(response.response_id, None)
            missing = kind is None
            status = "matched" if kind else "unmatched"
            self.state.last_platform_response = f"{status}:{response.response_id}"
            self.state.last_platform_response_ts = time.time()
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
            command_map = self.snapshot.command_map()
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

    def _publish_due_messages(self) -> None:
        now = time.time()
        with self.lock:
            inventory_due = (
                self.state.inventory_dirty
                or self.snapshot.inventory_dirty
                or now - self.state.last_inventory_ts >= self.config.inventory_interval_sec
            )
            state_due = self.state.state_dirty or now - self.state.last_state_ts >= self.config.state_interval_sec
        if inventory_due:
            self._publish_inventory()
        if state_due:
            self._publish_state(mode=0)

    def _publish_inventory(self) -> None:
        with self.lock:
            message_id = self.ids.next() if self.state.ack_enabled else None
            message = build_inventory(
                self.config,
                self.snapshot,
                message_id=message_id,
                ack_enabled=self.state.ack_enabled,
            )
        self._publish_d2p(message, kind="inventory")
        with self.lock:
            self.state.last_inventory_ts = time.time()
            self.state.inventory_dirty = False
            self.snapshot.mark_inventory_clean()

    def _publish_state(self, mode: int) -> None:
        with self.lock:
            message_id = self.ids.next() if self.state.ack_enabled else None
            message = build_state(
                self.config,
                self.snapshot,
                message_id=message_id,
                mode=mode,
                tracker=self.tracker,
                root_online=1 if self.state.local_connected else 0,
            )
        self._publish_d2p(message, kind="state")
        with self.lock:
            self.state.last_state_ts = time.time()
            self.state.state_dirty = False

    def _publish_d2p(self, message: dict[str, Any], *, kind: str) -> None:
        payload = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
        info = self.platform_client.publish(self.config.d2p_topic, payload=payload, qos=1, retain=False)
        self._check_publish_info(info, f"d2p {kind}")
        request_id = message.get("id")
        if isinstance(request_id, int):
            with self.lock:
                self.state.pending_requests[request_id] = kind
                while len(self.state.pending_requests) > self.config.max_pending_requests:
                    dropped_id, _kind = self.state.pending_requests.popitem(last=False)
                    self._record_error(f"dropped pending platform request id={dropped_id}")

    def _publish_p2d_ack(self, message: dict[str, Any]) -> None:
        payload = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
        info = self.platform_client.publish(self.config.d2p_topic, payload=payload, qos=1, retain=False)
        self._check_publish_info(info, "p2d ack")

    def _check_publish_info(self, info: Any, label: str) -> None:
        rc = getattr(info, "rc", None)
        success = getattr(mqtt, "MQTT_ERR_SUCCESS", 0)
        if rc not in (None, success):
            raise CommandError(-32050, f"{label} publish failed rc={rc}")

    def _record_error(self, message: str) -> None:
        with self.lock:
            self.state.last_error = self._redact_runtime_text(message)
            self.state.last_error_ts = time.time()
        LOGGER.warning("%s", self._redact_runtime_text(message))

    def runtime_status(self) -> dict[str, Any]:
        with self.lock:
            return {
                "localMqttConnected": self.state.local_connected,
                "platformMqttConnected": self.state.platform_connected,
                "rootOnline": self.state.local_connected,
                "ackMode": self.state.ack_enabled,
                "lastInventoryTs": self.state.last_inventory_ts or None,
                "lastStateTs": self.state.last_state_ts or None,
                "lastPlatformResponse": self.state.last_platform_response,
                "lastPlatformResponseTs": self.state.last_platform_response_ts or None,
                "lastCommandTs": self.state.last_command_ts or None,
                "pendingRequestCount": len(self.state.pending_requests),
                "lastError": self.state.last_error,
                "lastErrorTs": self.state.last_error_ts or None,
            }

    def _redact_runtime_text(self, text: str) -> str:
        redacted = text
        for secret in (
            self.config.platform.password,
            self.config.local_mqtt.password,
            self.config.web.token,
        ):
            if secret:
                redacted = redacted.replace(secret, "***")
        return redacted

    def _set_config_reference(self, config: AgentConfig) -> None:
        with self.lock:
            self.config = config


def main() -> None:
    parser = argparse.ArgumentParser(description="Run UMEC MQTT v3 WirenBoard agent")
    parser.add_argument("--config", default=None, help="Path to public JSON config")
    parser.add_argument("--secret", default=None, help="Path to secret JSON config")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, str(args.log_level).upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    config_path = Path(args.config) if args.config else DEFAULT_CONFIG_PATH
    secret_path = Path(args.secret) if args.secret else DEFAULT_SECRET_PATH
    config = load_config(config_path, secret_path)
    service = UmecAgentService(config, config_path=config_path, secret_path=secret_path)
    signal.signal(signal.SIGTERM, lambda _signum, _frame: service.stop())
    signal.signal(signal.SIGINT, lambda _signum, _frame: service.stop())
    service.run()


if __name__ == "__main__":
    main()
