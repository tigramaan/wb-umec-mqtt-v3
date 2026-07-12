from __future__ import annotations

import argparse
import getpass
import json
import os
import stat
import sys
from pathlib import Path


CONFIG_PATH = Path("/etc/umec/umec-agent.json")
SECRET_PATH = Path("/etc/umec/umec-agent.secret.json")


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
    args = parser.parse_args(argv)
    password = _resolve_password(args)

    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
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
        "inventory_interval_sec": 300,
        "state_interval_sec": 30,
        "include_virtual_devices": False,
        "ignored_devices": [],
        "service_devices": ["system", "network", "wbrules"],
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
        }
    }
    _write_json(CONFIG_PATH, config, 0o644)
    _write_json(SECRET_PATH, secret, 0o600)
    print(f"Wrote {CONFIG_PATH}")
    print(f"Wrote {SECRET_PATH}")
    print("Run: systemctl restart umec-agent")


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


def _write_json(path: Path, payload: dict[str, object], mode: int) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.chmod(tmp, mode)
    tmp.replace(path)


if __name__ == "__main__":
    main()
