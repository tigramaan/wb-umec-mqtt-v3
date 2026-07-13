import json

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
    redacted = redacted_config(config)
    assert redacted["platform"]["username_configured"] is True
    assert redacted["platform"]["password_configured"] is True
    assert redacted["web"]["access"] == "homeui"
    assert redacted["module_policy"]["physical_default"] is True
    assert redacted["module_policy"]["service_default"] is False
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
        ({**base, "web": {"enabled": "yes"}}, "web.enabled"),
        ({**base, "web": {"socket_path": "/tmp/homeui.sock"}}, "web.socket_path"),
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
