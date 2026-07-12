from __future__ import annotations

import argparse
import json
import logging
import signal
import ssl
import threading
import time
from dataclasses import dataclass
from typing import Any

try:
    import paho.mqtt.client as mqtt
except ImportError as exc:  # pragma: no cover - startup guard
    raise SystemExit("python3-paho-mqtt is required") from exc

from .commands import CommandError, extract_p2d_action
from .config import AgentConfig, load_config
from .http_api import AgentHttpServer
from .local_wb import WirenBoardSnapshot
from .protocol import (
    MessageIds,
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
    webui_enabled: bool = True
    ack_enabled: int = 1


class UmecAgentService:
    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self.snapshot = WirenBoardSnapshot(
            ignored_devices=config.ignored_devices,
            include_virtual_devices=config.include_virtual_devices,
        )
        self.state = RuntimeState()
        self.ids = MessageIds(int(time.time()))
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
            "ack_enabled": self.state.ack_enabled,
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
        self.state.local_connected = rc == 0
        if rc != 0:
            self._record_error(f"local MQTT connect failed rc={rc}")
            return
        for topic in LOCAL_TOPICS:
            client.subscribe(topic, qos=0)

    def _on_local_disconnect(self, _client: mqtt.Client, _userdata: Any, rc: int) -> None:
        self.state.local_connected = False
        if rc != 0:
            self._record_error(f"local MQTT disconnected rc={rc}")

    def _on_local_message(self, _client: mqtt.Client, _userdata: Any, msg: mqtt.MQTTMessage) -> None:
        try:
            self.snapshot.update_topic(msg.topic, msg.payload)
        except Exception as exc:  # noqa: BLE001
            self._record_error(f"local topic parse failed: {exc}")

    def _on_platform_connect(self, client: mqtt.Client, _userdata: Any, _flags: dict[str, Any], rc: int) -> None:
        self.state.platform_connected = rc == 0
        if rc != 0:
            self._record_error(f"platform MQTT connect failed rc={rc}")
            return
        client.subscribe(self.config.p2d_topic, qos=1)
        self._publish_inventory()
        self._publish_state(mode=1)

    def _on_platform_disconnect(self, _client: mqtt.Client, _userdata: Any, rc: int) -> None:
        self.state.platform_connected = False
        if rc != 0:
            self._record_error(f"platform MQTT disconnected rc={rc}")

    def _on_platform_message(self, _client: mqtt.Client, _userdata: Any, msg: mqtt.MQTTMessage) -> None:
        try:
            message = json.loads(msg.payload.decode("utf-8"))
            if not isinstance(message, dict):
                raise CommandError(-32600, "JSON-RPC message must be an object")
            if "method" not in message and ("result" in message or "error" in message):
                return
            action = extract_p2d_action(message)
            if action.ack_enabled is not None:
                self.state.ack_enabled = action.ack_enabled
            self._apply_writes(list(action.writes))
            if self.state.ack_enabled and "id" in message:
                self._publish_p2d_ack(build_success_response(message["id"]))
        except CommandError as exc:
            self._record_error(exc.message)
            try:
                request_id = json.loads(msg.payload.decode("utf-8")).get("id")
            except Exception:  # noqa: BLE001
                request_id = None
            if self.state.ack_enabled:
                self._publish_p2d_ack(build_error_response(request_id, exc.code, exc.message))
        except Exception as exc:  # noqa: BLE001
            self._record_error(f"platform message failed: {exc}")
            if self.state.ack_enabled:
                self._publish_p2d_ack(build_error_response(None, -32050, "Internal device error"))

    def _apply_writes(self, writes: list[tuple[str, str]]) -> None:
        command_map = self.snapshot.command_map()
        for code, value in writes:
            if code not in command_map:
                raise CommandError(-32602, f"unsupported command code: {code}")
            device_id, control_id = command_map[code]
            topic = f"/devices/{device_id}/controls/{control_id}/on"
            self.local_client.publish(topic, payload=value, qos=1, retain=False)

    def _publish_due_messages(self) -> None:
        now = time.time()
        if now - self.state.last_inventory_ts >= self.config.inventory_interval_sec:
            self._publish_inventory()
        if now - self.state.last_state_ts >= self.config.state_interval_sec:
            self._publish_state(mode=0)

    def _publish_inventory(self) -> None:
        message = build_inventory(
            self.config,
            self.snapshot,
            message_id=self.ids.next(),
        )
        self._publish_d2p(message)
        self.state.last_inventory_ts = time.time()

    def _publish_state(self, mode: int) -> None:
        message = build_state(
            self.config,
            self.snapshot,
            message_id=self.ids.next(),
            mode=mode,
        )
        self._publish_d2p(message)
        self.state.last_state_ts = time.time()

    def _publish_d2p(self, message: dict[str, Any]) -> None:
        payload = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
        self.platform_client.publish(self.config.d2p_topic, payload=payload, qos=1, retain=False)

    def _publish_p2d_ack(self, message: dict[str, Any]) -> None:
        payload = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
        self.platform_client.publish(self.config.d2p_topic, payload=payload, qos=1, retain=False)

    def _record_error(self, message: str) -> None:
        self.state.last_error = message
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

    from pathlib import Path

    config = load_config(
        Path(args.config) if args.config else None or Path("/etc/umec/umec-agent.json"),
        Path(args.secret) if args.secret else None or Path("/etc/umec/umec-agent.secret.json"),
    )
    service = UmecAgentService(config)
    signal.signal(signal.SIGTERM, lambda _signum, _frame: service.stop())
    signal.signal(signal.SIGINT, lambda _signum, _frame: service.stop())
    service.run()


if __name__ == "__main__":
    main()
