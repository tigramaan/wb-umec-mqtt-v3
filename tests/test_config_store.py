import json

import pytest

from umec_agent.config import AgentConfig, LocalMqttConfig, PlatformMqttConfig, WebUiConfig, load_config
from umec_agent.config_store import apply_config_update


def config():
    return AgentConfig(
        local_mqtt=LocalMqttConfig(username="local-user", password="local-secret"),
        platform=PlatformMqttConfig(
            host="iot.umec.space",
            tenant="tenant-a",
            device_id="wb-aw4otjo3-v3",
            username="platform-user",
            password="platform-secret",
            tls=True,
        ),
        web=WebUiConfig(enabled=True, host="127.0.0.1", port=8088, token="web-secret"),
    )


def test_config_update_preserves_replaces_and_removes_credentials(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    current = config()

    result = apply_config_update(
        current=current,
        payload={
            "config": {"platform": {"host": "iot2.umec.space"}},
            "credentials": {
                "platform": {"password": ""},
                "local_mqtt": {"password": "new-local"},
                "web": {"token": "new-token"},
            },
        },
        config_path=public,
        secret_path=secret,
    )

    assert result.restart_required is True
    saved = load_config(public, secret)
    assert saved.platform.host == "iot2.umec.space"
    assert saved.platform.password == "platform-secret"
    assert saved.local_mqtt.password == "new-local"
    assert saved.web.token == "new-token"
    assert oct(public.stat().st_mode & 0o777) == "0o644"
    assert oct(secret.stat().st_mode & 0o777) == "0o600"
    assert "platform-secret" not in public.read_text(encoding="utf-8")

    removed = apply_config_update(
        current=saved,
        payload={"credentials": {"platform": {"remove_password": True}, "local_mqtt": {"remove_password": True}}},
        config_path=public,
        secret_path=secret,
    )
    assert removed.restart_required is True
    secret_payload = json.loads(secret.read_text(encoding="utf-8"))
    assert secret_payload["platform"]["password"] is None
    assert secret_payload["local_mqtt"]["password"] is None


def test_config_update_rejects_unknown_fields_without_writing(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"

    with pytest.raises(ValueError, match="unknown field"):
        apply_config_update(
            current=config(),
            payload={"config": {"platform": {"v1_topic": "bad"}}},
            config_path=public,
            secret_path=secret,
        )

    assert not public.exists()
    assert not secret.exists()


def test_config_update_noop_has_no_restart_or_write(tmp_path):
    current = config()
    result = apply_config_update(
        current=current,
        payload={"config": {}, "credentials": {"platform": {"password": ""}}},
        config_path=tmp_path / "config.json",
        secret_path=tmp_path / "secret.json",
    )

    assert result.restart_required is False


def test_config_update_rejects_removing_web_token_while_enabled(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    with pytest.raises(ValueError, match="web.token"):
        apply_config_update(
            current=config(),
            payload={"credentials": {"web": {"remove_token": True}}},
            config_path=public,
            secret_path=secret,
        )
    assert not public.exists()
    assert not secret.exists()


def test_config_pair_transaction_rolls_back_second_replace_with_modes_and_no_leaks(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    public.write_text("old-public\n", encoding="utf-8")
    secret.write_text("old-secret\n", encoding="utf-8")
    public.chmod(0o640)
    secret.chmod(0o600)
    calls = []

    def fail_second(src, dst):
        calls.append(dst)
        if len(calls) == 2:
            raise OSError("injected second replace failure")
        return __import__("os").replace(src, dst)

    with pytest.raises(OSError, match="injected"):
        apply_config_update(
            current=config(),
            payload={"config": {"platform": {"host": "iot2.umec.space"}}},
            config_path=public,
            secret_path=secret,
            replace_file=fail_second,
        )

    assert public.read_text(encoding="utf-8") == "old-public\n"
    assert secret.read_text(encoding="utf-8") == "old-secret\n"
    assert oct(public.stat().st_mode & 0o777) == "0o640"
    assert oct(secret.stat().st_mode & 0o777) == "0o600"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["config.json", "secret.json"]


def test_config_pair_transaction_first_replace_failure_preserves_absent_files(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"

    def fail_first(_src, _dst):
        raise OSError("injected first replace failure")

    with pytest.raises(OSError, match="injected"):
        apply_config_update(
            current=config(),
            payload={"config": {"platform": {"host": "iot2.umec.space"}}},
            config_path=public,
            secret_path=secret,
            replace_file=fail_first,
        )

    assert not public.exists()
    assert not secret.exists()
    assert list(tmp_path.iterdir()) == []
