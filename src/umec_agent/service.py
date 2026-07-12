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
from .config import AgentConfig, load_config
from .http_api import AgentHttpServer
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
    webui_enabled: bool = True
    ack_enabled: int = 1
    inventory_dirty: bool = True
    state_dirty: bool = False
    last_platform_response: str | None = None
    last_platform_response_ts: float = 0.0
    last_command_ts: float = 0.0
    pending_requests: OrderedDict[int, str] = field(default_factory=OrderedDict)


class UmecAgentService:
    def __init__(self, config: AgentConfig) -> None:
        self.config = config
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
        self.http_server = AgentHttpServer(config.http_host, config.http_port, self.status)
        self.http_thread = threading.Thread(target=self.http_server.serve_forever, daemon=True)
        self._configure_clients()

    def run(self) -> None:
        self.http_thread.start()
        self._connect_clients()
        self.local_client.loop_start()
        self.platform_client.loop_start()
        LOGGER.info("UMEC agent started for %s/%s", self.config.platform.tenant, self.config.platform.device_id)
        try:
            while not self.stop_event.is_set():
                self._publish_due_messages()
                self.stop_event.wait(1.0)
        finally:
            self.local_client.loop_stop()
            self.platform_client.loop_stop()
            self.http_server.shutdown()
            self.local_client.disconnect()
            self.platform_client.disconnect()

    def stop(self) -> None:
        self.stop_event.set()

    def status(self) -> dict[str, Any]:
        with self.lock:
            devices = [
                {
                    "id": device.id,
                    "title": device.display_name(),
                    "virtual": device.virtual,
                    "controls": len(device.controls),
                }
                for device in self.snapshot.module_devices()
            ]
            return {
                "mqtt_connected": self.state.platform_connected,
                "cloud_connected": self.state.platform_connected,
                "local_mqtt_connected": self.state.local_connected,
                "ble_advertising": False,
                "webui_enabled": self.state.webui_enabled,
                "protocol": "mqtt-connector-v3",
                "tenant": self.config.platform.tenant,
                "device_id": self.config.platform.device_id,
                "d2p_topic": self.config.d2p_topic,
                "p2d_topic": self.config.p2d_topic,
                "last_inventory_ts": int(self.state.last_inventory_ts or 0),
                "last_state_ts": int(self.state.last_state_ts or 0),
                "last_error": self.state.last_error,
                "last_error_ts": int(self.state.last_error_ts or 0),
                "ack_enabled": self.state.ack_enabled,
                "pending_requests": len(self.state.pending_requests),
                "pending_request_ids": list(self.state.pending_requests),
                "inventory_dirty": self.state.inventory_dirty or self.snapshot.inventory_dirty,
                "state_dirty": self.state.state_dirty,
                "last_platform_response": self.state.last_platform_response,
                "last_platform_response_ts": int(self.state.last_platform_response_ts or 0),
                "last_command_ts": int(self.state.last_command_ts or 0),
                "devices": devices,
                "included_map": {item["id"]: True for item in devices},
            }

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
        if rc != 0:
            self._record_error(f"local MQTT connect failed rc={rc}")
            return
        for topic in LOCAL_TOPICS:
            client.subscribe(topic, qos=0)

    def _on_local_disconnect(self, _client: mqtt.Client, _userdata: Any, rc: int) -> None:
        with self.lock:
            self.state.local_connected = False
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
            parsed = parse_platform_payload(msg.payload, ack_enabled=ack_enabled)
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
        for write in action.writes:
            if write.module_id is None:
                raise CommandError(-32602, f"unsupported root target: {write.code}")
            target = command_map.get((write.module_id, write.code))
            if target is None:
                raise CommandError(-32602, f"unsupported command target: {write.module_id}/{write.code}")
            device_id, control_id, kind = target
            if kind != write.kind:
                raise CommandError(-32602, f"unsupported {write.kind} target: {write.module_id}/{write.code}")
            topic = f"/devices/{device_id}/controls/{control_id}/on"
            info = self.local_client.publish(topic, payload=write.value, qos=1, retain=False)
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
            self.state.last_error = message
            self.state.last_error_ts = time.time()
        LOGGER.warning("%s", message)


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

    config = load_config(
        Path(args.config) if args.config else Path("/etc/umec/umec-agent.json"),
        Path(args.secret) if args.secret else Path("/etc/umec/umec-agent.secret.json"),
    )
    service = UmecAgentService(config)
    signal.signal(signal.SIGTERM, lambda _signum, _frame: service.stop())
    signal.signal(signal.SIGINT, lambda _signum, _frame: service.stop())
    service.run()


if __name__ == "__main__":
    main()
