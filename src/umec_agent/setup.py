from __future__ import annotations

import argparse
import getpass
import json
import os
import stat
import sys
from pathlib import Path

from .config import load_config_from_raw
from .config_store import write_config_pair


CONFIG_PATH = Path("/etc/umec/wb-umec-mqtt-v3-agent.json")
SECRET_PATH = Path("/etc/umec/wb-umec-mqtt-v3-agent.secret.json")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Configure UMEC MQTT v3 agent")
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, default=8883)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--device-id", required=True)
    parser.add_argument("--username")
    secret_group = parser.add_mutually_exclusive_group()
    secret_group.add_argument("--password-stdin", action="store_true")
    secret_group.add_argument("--password-file")
    parser.add_argument("--ca-file")
    parser.add_argument("--insecure-tls", action="store_true")
    parser.add_argument("--local-host", default="127.0.0.1")
    parser.add_argument("--local-port", type=int, default=1883)
    parser.add_argument("--web-enabled", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--homeui-socket", default="/run/wb-umec-mqtt-v3-agent/homeui.sock")
    args = parser.parse_args(argv)
    password = _resolve_password(args)

    config = {
        "local_mqtt": {
            "host": args.local_host,
            "port": args.local_port,
        },
        "platform": {
            "host": args.host,
            "port": args.port,
            "tenant": args.tenant,
            "device_id": args.device_id,
            "tls": True,
            "ca_file": args.ca_file,
            "insecure_tls": args.insecure_tls,
        },
        "web": {
            "enabled": args.web_enabled,
            "socket_path": args.homeui_socket,
        },
        "inventory_interval_sec": 300,
        "state_interval_sec": 30,
        "include_virtual_devices": False,
        "ignored_devices": [],
        "service_devices": ["system", "network"],
        "module_policy": {"physical_default": True, "service_default": False, "overrides": {}},
        "control_policy": {"default_selected": True, "default_heartbeat_sec": 60, "devices": {}},
        "max_modules": 256,
        "max_controls_per_module": 512,
        "max_pending_requests": 128,
        "max_payload_bytes": 65536,
        "max_p2d_entries": 128,
    }
    secret = {
        "platform": {
            "username": args.username,
            "password": password,
        },
    }
    validated = load_config_from_raw(config, secret)
    write_config_pair(
        CONFIG_PATH,
        {
            "local_mqtt": config["local_mqtt"],
            "platform": config["platform"],
            "web": config["web"],
            "inventory_interval_sec": validated.inventory_interval_sec,
            "state_interval_sec": validated.state_interval_sec,
            "include_virtual_devices": validated.include_virtual_devices,
            "ignored_devices": list(validated.ignored_devices),
            "service_devices": list(validated.service_devices),
            "module_policy": {
                "physical_default": validated.module_policy.physical_default,
                "service_default": validated.module_policy.service_default,
                "overrides": dict(validated.module_policy.overrides),
            },
            "control_policy": {
                "default_selected": validated.control_policy.default_selected,
                "default_heartbeat_sec": validated.control_policy.default_heartbeat_sec,
                "devices": {},
            },
            "max_modules": validated.max_modules,
            "max_controls_per_module": validated.max_controls_per_module,
            "max_pending_requests": validated.max_pending_requests,
            "max_payload_bytes": validated.max_payload_bytes,
            "max_p2d_entries": validated.max_p2d_entries,
        },
        0o644,
        SECRET_PATH,
        secret,
        0o600,
    )
    print(f"Wrote config store for {CONFIG_PATH}")
    print(f"Wrote secret store for {SECRET_PATH}")
    print("Run: systemctl restart wb-umec-mqtt-v3-agent")


def _resolve_password(args: argparse.Namespace) -> str | None:
    if args.password_stdin:
        return sys.stdin.readline().rstrip("\n")
    if args.password_file:
        path = Path(args.password_file)
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & 0o077:
            raise SystemExit(f"{path} must not be readable by group or others")
        return path.read_text(encoding="utf-8").rstrip("\n")
    if args.username and sys.stdin.isatty():
        return getpass.getpass("Platform MQTT password: ")
    return None


def _read_private_file(filename: str) -> str:
    path = Path(filename)
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        raise SystemExit(f"{path} must not be readable by group or others")
    return path.read_text(encoding="utf-8").rstrip("\n")


if __name__ == "__main__":
    main()
