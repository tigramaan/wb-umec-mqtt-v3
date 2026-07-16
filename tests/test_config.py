import json
import os

import pytest

from umec_agent.config import load_config, redacted_config


def test_config_validation_defaults_service_devices_and_redacts_secrets(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    public.write_text(
        json.dumps(
            {
                "platform": {
                    "host": "iot.umec.space",
                    "tenant": "tenant-a",
                    "device_id": "wb",
                }
            }
        ),
        encoding="utf-8",
    )
    secret.write_text(
        json.dumps({"platform": {"username": "user", "password": "secret-token"}}),
        encoding="utf-8",
    )

    config = load_config(public, secret)
    assert config.ignored_devices == ()
    assert config.service_devices == ("system", "network")
    assert config.max_payload_bytes == 65536
    assert config.max_p2d_entries == 128
    assert config.platform_response_timeout_sec == 60
    assert config.platform.transport == "tcp"
    assert config.platform.websocket_path == "/mqtt"
    assert config.platform.protocol_version == "3.1.1"
    assert config.platform.mtls_configured is False
    redacted = redacted_config(config)
    assert redacted["platform"]["username_configured"] is True
    assert redacted["platform"]["password_configured"] is True
    assert redacted["web"]["access"] == "homeui"
    assert redacted["module_policy"]["physical_default"] is True
    assert redacted["module_policy"]["service_default"] is False
    assert redacted["control_policy"] == {
        "default_selected": True,
        "default_heartbeat_sec": 60,
        "default_numeric_min_interval_sec": 5,
        "devices": {},
    }
    assert "secret-token" not in json.dumps(redacted)
    assert "***" not in json.dumps(redacted)


def test_config_rejects_out_of_bounds_and_truthy_string_coercion(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    secret.write_text("{}", encoding="utf-8")

    base = {
        "platform": {
            "host": "iot.umec.space",
            "tenant": "tenant-a",
            "device_id": "wb",
        }
    }
    for patch, message in [
        ({"platform": {**base["platform"], "port": 70000}}, "platform.port"),
        ({"platform": {**base["platform"], "device_id": "bad/id"}}, "platform.device_id"),
        ({"platform": {**base["platform"], "tls": "true"}}, "platform.tls"),
        ({"platform": {**base["platform"], "tls": False, "ca_file": "/tmp/ca.pem"}}, "ca_file"),
        ({**base, "include_virtual_devices": "false"}, "include_virtual_devices"),
        ({**base, "state_interval_sec": 0}, "state_interval_sec"),
        ({**base, "max_payload_bytes": 1048577}, "max_payload_bytes"),
        ({**base, "platform_response_timeout_sec": 0}, "platform_response_timeout_sec"),
        ({**base, "web": {"enabled": "yes"}}, "web.enabled"),
        ({**base, "web": {"socket_path": "/tmp/homeui.sock"}}, "web.socket_path"),
        ({"platform": {**base["platform"], "transport": "quic"}}, "platform.transport"),
        ({"platform": {**base["platform"], "protocol_version": "3.1"}}, "platform.protocol_version"),
        ({"platform": {**base["platform"], "websocket_path": "mqtt"}}, "websocket_path"),
        ({"platform": {**base["platform"], "websocket_path": "/a/../mqtt"}}, "websocket_path"),
        ({"platform": {**base["platform"], "client_cert_file": "/root/cert.pem"}}, "configured together"),
        ({"platform": {**base["platform"], "tls": False, "client_key_password": "x"}}, "client_key_password"),
    ]:
        public.write_text(json.dumps(patch), encoding="utf-8")
        secret.write_text("{}", encoding="utf-8")
        with pytest.raises(ValueError, match=message):
            load_config(public, secret)


def test_config_merges_local_and_web_secrets(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    public.write_text(
        json.dumps(
            {
                "platform": {"host": "iot.umec.space", "tenant": "tenant-a", "device_id": "wb"},
                "local_mqtt": {"host": "127.0.0.1", "port": 1883},
                "web": {"enabled": True, "socket_path": "/run/test/homeui.sock"},
            }
        ),
        encoding="utf-8",
    )
    secret.write_text(
        json.dumps(
            {
                "local_mqtt": {"username": "local", "password": "local-secret"},
                "web": {"token": "legacy-web-secret"},
            }
        ),
        encoding="utf-8",
    )

    config = load_config(public, secret)

    assert config.local_mqtt.username == "local"
    assert config.local_mqtt.password == "local-secret"
    assert config.web.socket_path == "/run/test/homeui.sock"
    assert "web-secret" not in json.dumps(redacted_config(config))


def test_module_policy_overrides_and_legacy_selected_modules_are_preserved(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    secret.write_text("{}", encoding="utf-8")
    base = {"platform": {"host": "iot.umec.space", "tenant": "tenant-a", "device_id": "wb"}}

    public.write_text(json.dumps({**base, "selected_modules": ["metrics", "wb-gpio"]}), encoding="utf-8")
    migrated = load_config(public, secret)
    assert migrated.module_policy.overrides == {"metrics": True, "wb-gpio": True}

    public.write_text(
        json.dumps(
            {
                **base,
                "module_policy": {
                    "physical_default": True,
                    "service_default": False,
                    "overrides": {"metrics": True, "wb-gpio": False},
                },
            }
        ),
        encoding="utf-8",
    )
    explicit = load_config(public, secret)
    assert explicit.module_policy.overrides == {"metrics": True, "wb-gpio": False}


def test_control_policy_defaults_preserve_all_existing_controls_and_typed_overrides_round_trip(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    secret.write_text("{}", encoding="utf-8")
    base = {"platform": {"host": "iot.umec.space", "tenant": "tenant-a", "device_id": "wb"}}

    public.write_text(json.dumps(base), encoding="utf-8")
    migrated = load_config(public, secret)
    assert migrated.control_policy.default_selected is True
    assert migrated.control_policy.default_heartbeat_sec == 60
    assert migrated.control_policy.default_numeric_min_interval_sec == 5
    assert migrated.control_policy.selected("WB-MSWv4", "Temperature") is True
    assert migrated.control_policy.heartbeat_sec("WB-MSWv4", "Temperature") == 60

    public.write_text(
        json.dumps(
            {
                **base,
                "control_policy": {
                    "default_selected": True,
                    "default_heartbeat_sec": 90,
                    "default_numeric_min_interval_sec": 7,
                    "devices": {
                        "WB-MSWv4": {
                            "Temperature": {"selected": True, "heartbeat_sec": 120, "threshold": 0.25},
                            "CO2": {"selected": False},
                        }
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    configured = load_config(public, secret)
    assert configured.control_policy.selected("WB-MSWv4", "CO2") is False
    assert configured.control_policy.heartbeat_sec("WB-MSWv4", "Temperature") == 120
    assert configured.control_policy.default_numeric_min_interval_sec == 7
    assert configured.control_policy.heartbeat_sec("WB-MSWv4", "Humidity") == 90


@pytest.mark.parametrize(
    "control_policy,match",
    [
        ({"default_selected": "yes"}, "default_selected"),
        ({"default_heartbeat_sec": 0}, "default_heartbeat_sec"),
        ({"devices": []}, "devices"),
        ({"devices": {"bad/id": {}}}, "device id"),
        ({"devices": {"dev": {"ctrl": {"heartbeat_sec": 86401}}}}, "heartbeat_sec"),
        ({"devices": {"dev": {"ctrl": {"threshold": -1}}}}, "finite and non-negative"),
        ({"devices": {"dev": {"ctrl": {"threshold": float("nan")}}}}, "finite and non-negative"),
        ({"devices": {"dev": {"ctrl": {"unknown": True}}}}, "unknown field"),
    ],
)
def test_control_policy_rejects_malformed_and_unbounded_fields(tmp_path, control_policy, match):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    secret.write_text("{}", encoding="utf-8")
    public.write_text(
        json.dumps(
            {
                "platform": {"host": "iot.umec.space", "tenant": "tenant-a", "device_id": "wb"},
                "control_policy": control_policy,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=match):
        load_config(public, secret)


def test_mtls_files_are_private_root_owned_and_password_stays_secret(tmp_path, monkeypatch):
    cert = tmp_path / "client.crt"
    key = tmp_path / "client.key"
    cert.write_text("certificate", encoding="utf-8")
    key.write_text("private key", encoding="utf-8")
    os.chmod(cert, 0o600)
    os.chmod(key, 0o600)
    real_lstat = os.lstat
    monkeypatch.setattr("umec_agent.config.os.lstat", lambda path: type("Info", (), {
        "st_mode": real_lstat(path).st_mode, "st_uid": 0,
    })())
    public = {
        "platform": {
            "host": "iot.umec.space", "tenant": "tenant-a", "device_id": "wb",
            "client_cert_file": str(cert), "client_key_file": str(key),
        }
    }
    config = __import__("umec_agent.config", fromlist=["load_config_from_raw"]).load_config_from_raw(
        public, {"platform": {"client_key_password": "key-secret"}}
    )
    assert config.platform.mtls_configured is True
    assert config.platform.client_key_password == "key-secret"
    redacted = json.dumps(redacted_config(config))
    assert "key-secret" not in redacted
    assert str(cert) not in redacted
    os.chmod(key, 0o640)
    with pytest.raises(ValueError, match="not accessible by group"):
        __import__("umec_agent.config", fromlist=["load_config_from_raw"]).load_config_from_raw(public)
