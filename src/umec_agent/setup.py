from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


CONFIG_PATH = Path("/etc/umec/umec-agent.json")
SECRET_PATH = Path("/etc/umec/umec-agent.secret.json")


def main() -> None:
    parser = argparse.ArgumentParser(description="Configure UMEC MQTT v3 agent")
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, default=8883)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--device-id", required=True)
    parser.add_argument("--username")
    parser.add_argument("--password")
    parser.add_argument("--ca-file")
    parser.add_argument("--insecure-tls", action="store_true")
    parser.add_argument("--local-host", default="127.0.0.1")
    parser.add_argument("--local-port", type=int, default=1883)
    args = parser.parse_args()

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
        "http_host": "127.0.0.1",
        "http_port": 8088,
        "inventory_interval_sec": 300,
        "state_interval_sec": 30,
        "stale_after_sec": 120,
        "include_virtual_devices": False,
        "ignored_devices": ["umec_agent"],
        "service_devices": ["system", "network", "wbrules"],
        "max_modules": 256,
        "max_controls_per_module": 512,
        "max_pending_requests": 128,
    }
    secret = {
        "platform": {
            "username": args.username,
            "password": args.password,
        }
    }
    _write_json(CONFIG_PATH, config, 0o644)
    _write_json(SECRET_PATH, secret, 0o600)
    print(f"Wrote {CONFIG_PATH}")
    print(f"Wrote {SECRET_PATH}")
    print("Run: systemctl restart umec-agent")


def _write_json(path: Path, payload: dict[str, object], mode: int) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.chmod(tmp, mode)
    tmp.replace(path)


if __name__ == "__main__":
    main()
