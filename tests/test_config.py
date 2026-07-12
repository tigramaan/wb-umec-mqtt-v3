import json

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
    assert config.ignored_devices == ("umec_agent",)
    assert config.service_devices == ("system", "network", "wbrules")
    redacted = redacted_config(config)
    assert redacted["platform"]["username"] is True
    assert redacted["platform"]["password"] == "***"
    assert "secret-token" not in json.dumps(redacted)
