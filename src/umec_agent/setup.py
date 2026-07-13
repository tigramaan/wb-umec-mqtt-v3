from __future__ import annotations

import argparse
import getpass
import json
import os
import secrets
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
    web_token_group = parser.add_mutually_exclusive_group()
    web_token_group.add_argument("--web-token-stdin", action="store_true")
    web_token_group.add_argument("--web-token-file")
    web_token_group.add_argument("--generate-web-token", action="store_true")
    parser.add_argument("--ca-file")
    parser.add_argument("--insecure-tls", action="store_true")
    parser.add_argument("--local-host", default="127.0.0.1")
    parser.add_argument("--local-port", type=int, default=1883)
    parser.add_argument("--web-enabled", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--web-host", default="0.0.0.0")
    parser.add_argument("--web-port", type=int, default=8088)
    args = parser.parse_args(argv)
    password = _resolve_password(args)
    web_token, generated_web_token = _resolve_web_token(args)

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
            "host": args.web_host,
            "port": args.web_port,
        },
        "inventory_interval_sec": 300,
        "state_interval_sec": 30,
        "include_virtual_devices": False,
        "ignored_devices": [],
        "service_devices": ["system", "network"],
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
        "web": {
            "token": web_token,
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
    if generated_web_token:
        print(f"Generated WebUI bearer token stored in the secret generation for {SECRET_PATH}")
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


def _resolve_web_token(args: argparse.Namespace) -> tuple[str, bool]:
    if args.web_token_stdin:
        return sys.stdin.readline().rstrip("\n"), False
    if args.web_token_file:
        return _read_private_file(args.web_token_file), False
    if args.generate_web_token or not sys.stdin.isatty():
        return secrets.token_urlsafe(32), True
    token = getpass.getpass("WebUI bearer token (empty to generate): ")
    if token:
        return token, False
    return secrets.token_urlsafe(32), True


def _read_private_file(filename: str) -> str:
    path = Path(filename)
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        raise SystemExit(f"{path} must not be readable by group or others")
    return path.read_text(encoding="utf-8").rstrip("\n")


if __name__ == "__main__":
    main()
