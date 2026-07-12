import json
import os

import pytest

from umec_agent.config import AgentConfig, LocalMqttConfig, PlatformMqttConfig, WebUiConfig, load_config
import umec_agent.config_pair_store as pair_store
from umec_agent.config_pair_store import load_config_pair, write_config_pair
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
    public_generation, secret_generation = _active_generation_paths(public, secret)
    assert oct(public_generation.stat().st_mode & 0o777) == "0o644"
    assert oct(secret_generation.stat().st_mode & 0o777) == "0o600"
    assert "platform-secret" not in public_generation.read_text(encoding="utf-8")

    removed = apply_config_update(
        current=saved,
        payload={"credentials": {"platform": {"remove_password": True}, "local_mqtt": {"remove_password": True}}},
        config_path=public,
        secret_path=secret,
    )
    assert removed.restart_required is True
    _public_payload, secret_payload = load_config_pair(public, secret)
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


def test_config_pair_failure_before_pointer_commit_preserves_old_loaded_pair(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    _write_config(public, secret, config())
    old = load_config(public, secret)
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

    assert load_config(public, secret) == old


def test_config_pair_pointer_replace_failure_preserves_old_loaded_pair_and_reports(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    _write_config(public, secret, config())
    old = load_config(public, secret)

    def fail_pointer(src, dst):
        if dst == pair_store._pointer_path(tmp_path, public):
            raise OSError("injected pointer replace failure")
        return os.replace(src, dst)

    with pytest.raises(OSError, match="injected"):
        apply_config_update(
            current=config(),
            payload={"config": {"platform": {"host": "iot2.umec.space"}}},
            config_path=public,
            secret_path=secret,
            replace_file=fail_pointer,
        )

    assert load_config(public, secret) == old


def test_short_writes_loop_until_complete_bytes(tmp_path, monkeypatch):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    real_write = pair_store.os.write

    def short_write(fd, data):
        return real_write(fd, bytes(data[:3]))

    monkeypatch.setattr(pair_store.os, "write", short_write)

    _write_config(public, secret, config())

    saved = load_config(public, secret)
    assert saved.platform.password == "platform-secret"
    public_payload, secret_payload = load_config_pair(public, secret)
    assert public_payload["platform"]["host"] == "iot.umec.space"
    assert secret_payload["web"]["token"] == "web-secret"


def test_write_failure_preserves_active_generation(tmp_path, monkeypatch):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    _write_config(public, secret, config())
    old = load_config(public, secret)
    real_write = pair_store.os.write
    calls = 0

    def failing_write(fd, data):
        nonlocal calls
        calls += 1
        if calls > 2:
            raise OSError("injected write failure")
        return real_write(fd, data)

    monkeypatch.setattr(pair_store.os, "write", failing_write)

    with pytest.raises(OSError, match="injected write failure"):
        apply_config_update(
            current=old,
            payload={"config": {"platform": {"host": "iot2.umec.space"}}},
            config_path=public,
            secret_path=secret,
        )

    assert load_config(public, secret) == old


def test_pointer_selects_matching_public_and_secret_generation_only(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    _write_config(public, secret, config())
    updated = AgentConfig(
        local_mqtt=LocalMqttConfig(username="local-user", password="second-local"),
        platform=PlatformMqttConfig(host="iot2.umec.space", tenant="tenant-a", device_id="wb-aw4otjo3-v3", password="second"),
        web=WebUiConfig(enabled=True, host="127.0.0.1", port=8088, token="second-web"),
    )
    _write_config(public, secret, updated)

    assert load_config(public, secret) == updated

    public_generation, secret_generation = _active_generation_paths(public, secret)
    secret_generation.unlink()
    with pytest.raises(FileNotFoundError):
        load_config(public, secret)
    assert public_generation.exists()


def test_corrupt_or_unsafe_pointer_and_missing_generation_fail_closed(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    public.write_text(json.dumps({"platform": {"host": "direct", "device_id": "direct"}}), encoding="utf-8")
    secret.write_text(json.dumps({"web": {"token": "direct-token"}}), encoding="utf-8")
    pointer = pair_store._pointer_path(tmp_path, public)
    pointer.write_text(json.dumps({"generation": "../bad"}), encoding="utf-8")

    with pytest.raises(ValueError, match="unsafe"):
        load_config(public, secret)

    pointer.write_text(json.dumps({"generation": "0" * 32}), encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        load_config(public, secret)


def test_direct_layout_loads_only_when_pointer_absent(tmp_path):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    public.write_text(
        json.dumps({"platform": {"host": "iot.umec.space", "tenant": "tenant-a", "device_id": "wb-aw4otjo3-v3"}}),
        encoding="utf-8",
    )
    secret.write_text(json.dumps({"web": {"token": "direct-token"}}), encoding="utf-8")

    assert load_config(public, secret).web.token == "direct-token"


def test_directory_fsyncs_are_not_swallowed(tmp_path, monkeypatch):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    real_fsync = pair_store.os.fsync
    fsync_calls = []

    def recording_fsync(fd):
        fsync_calls.append(os.readlink(f"/proc/self/fd/{fd}"))
        return real_fsync(fd)

    monkeypatch.setattr(pair_store.os, "fsync", recording_fsync)

    _write_config(public, secret, config())

    assert str(tmp_path) in fsync_calls
    assert str(pair_store._generation_dir(tmp_path, public)) in fsync_calls


def test_cleanup_errors_are_reported_without_changing_active_generation(tmp_path, monkeypatch):
    public = tmp_path / "config.json"
    secret = tmp_path / "secret.json"
    current = config()
    for idx in range(pair_store.RETAIN_INACTIVE_GENERATIONS + 2):
        current = AgentConfig(
            local_mqtt=config().local_mqtt,
            platform=PlatformMqttConfig(host=f"iot{idx}.umec.space", tenant="tenant-a", device_id="wb-aw4otjo3-v3"),
            web=config().web,
        )
        _write_config(public, secret, current)
    old = load_config(public, secret)
    original_unlink = pair_store.Path.unlink

    def failing_unlink(path):
        if path.name.endswith(".public.json"):
            raise OSError("cleanup denied")
        return original_unlink(path)

    monkeypatch.setattr(pair_store.Path, "unlink", failing_unlink)

    with pytest.raises(OSError, match="cleanup denied"):
        _write_config(
            public,
            secret,
            AgentConfig(
                local_mqtt=config().local_mqtt,
                platform=PlatformMqttConfig(host="new.umec.space", tenant="tenant-a", device_id="wb-aw4otjo3-v3"),
                web=config().web,
            ),
        )

    assert load_config(public, secret) == old


def _write_config(public, secret, value):
    write_config_pair(
        public,
        {
            "local_mqtt": {"host": value.local_mqtt.host, "port": value.local_mqtt.port},
            "platform": {
                "host": value.platform.host,
                "port": value.platform.port,
                "tenant": value.platform.tenant,
                "device_id": value.platform.device_id,
                "tls": value.platform.tls,
                "ca_file": value.platform.ca_file,
                "insecure_tls": value.platform.insecure_tls,
            },
            "web": {"enabled": value.web.enabled, "host": value.web.host, "port": value.web.port},
            "inventory_interval_sec": value.inventory_interval_sec,
            "state_interval_sec": value.state_interval_sec,
            "include_virtual_devices": value.include_virtual_devices,
            "ignored_devices": list(value.ignored_devices),
            "service_devices": list(value.service_devices),
            "max_modules": value.max_modules,
            "max_controls_per_module": value.max_controls_per_module,
            "max_pending_requests": value.max_pending_requests,
            "max_payload_bytes": value.max_payload_bytes,
            "max_p2d_entries": value.max_p2d_entries,
        },
        0o644,
        secret,
        {
            "platform": {"username": value.platform.username, "password": value.platform.password},
            "local_mqtt": {"username": value.local_mqtt.username, "password": value.local_mqtt.password},
            "web": {"token": value.web.token},
        },
        0o600,
    )


def _active_generation_paths(public, secret):
    _public_payload, _secret_payload = load_config_pair(public, secret)
    generation = json.loads(pair_store._pointer_path(public.parent, public).read_text(encoding="utf-8"))["generation"]
    return pair_store._generation_paths(public.parent, public, generation)
