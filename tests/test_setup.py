import io
import json
import os

import pytest

from umec_agent import setup
import umec_agent.config_pair_store as pair_store
from umec_agent.config_pair_store import load_config_pair


def _paths(tmp_path, monkeypatch):
    config = tmp_path / "wb-umec-mqtt-v3-agent.json"
    secret = tmp_path / "wb-umec-mqtt-v3-agent.secret.json"
    monkeypatch.setattr(setup, "CONFIG_PATH", config)
    monkeypatch.setattr(setup, "SECRET_PATH", secret)
    return config, secret


def _base_args():
    return [
        "--host",
        "iot.umec.space",
        "--tenant",
        "tenant-a",
        "--device-id",
        "wb-aw4otjo3-v3",
        "--username",
        "user",
    ]


def test_setup_rejects_password_argv(tmp_path, monkeypatch):
    _paths(tmp_path, monkeypatch)
    with pytest.raises(SystemExit):
        setup.main([*_base_args(), "--password", "secret"])


def test_setup_reads_password_stdin_and_writes_expected_modes(tmp_path, monkeypatch):
    config_path, secret_path = _paths(tmp_path, monkeypatch)
    monkeypatch.setattr(setup.sys, "stdin", io.StringIO("secret-token\n"))

    setup.main([*_base_args(), "--password-stdin"])

    public, secret = load_config_pair(config_path, secret_path)
    assert public["ignored_devices"] == []
    assert "password" not in json.dumps(public)
    assert "token" not in json.dumps(public)
    assert public["web"] == {"enabled": True, "host": "0.0.0.0", "port": 8088}
    assert secret["platform"]["password"] == "secret-token"
    assert isinstance(secret["web"]["token"], str)
    assert secret["web"]["token"]
    generation = json.loads(pair_store._pointer_path(config_path.parent, config_path).read_text(encoding="utf-8"))["generation"]
    public_generation, secret_generation = pair_store._generation_paths(config_path.parent, config_path, generation)
    assert oct(public_generation.stat().st_mode & 0o777) == "0o644"
    assert oct(secret_generation.stat().st_mode & 0o777) == "0o600"


def test_setup_generated_web_token_is_not_printed(tmp_path, monkeypatch, capsys):
    _config_path, secret_path = _paths(tmp_path, monkeypatch)
    monkeypatch.setattr(setup.secrets, "token_urlsafe", lambda _size: "generated-secret-token")

    setup.main([*_base_args(), "--generate-web-token"])

    output = capsys.readouterr().out
    assert "generated-secret-token" not in output
    assert str(secret_path) in output
    _public, secret = load_config_pair(_config_path, secret_path)
    assert secret["web"]["token"] == "generated-secret-token"


def test_setup_validates_before_writing_any_file(tmp_path, monkeypatch):
    config_path, secret_path = _paths(tmp_path, monkeypatch)

    with pytest.raises(ValueError, match="platform.port"):
        setup.main([*_base_args(), "--port", "70000"])

    assert not config_path.exists()
    assert not secret_path.exists()


def test_setup_rejects_enabled_web_without_token_and_writes_nothing(tmp_path, monkeypatch):
    config_path, secret_path = _paths(tmp_path, monkeypatch)
    monkeypatch.setattr(setup.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(setup.getpass, "getpass", lambda _prompt: "   ")

    with pytest.raises(ValueError, match="web.token"):
        setup.main([*_base_args()])

    assert not config_path.exists()
    assert not secret_path.exists()


def test_setup_reads_permission_checked_password_file(tmp_path, monkeypatch):
    _config_path, secret_path = _paths(tmp_path, monkeypatch)
    password_file = tmp_path / "password"
    password_file.write_text("file-secret\n", encoding="utf-8")
    os.chmod(password_file, 0o600)

    setup.main([*_base_args(), "--password-file", str(password_file)])

    _public, secret = load_config_pair(_config_path, secret_path)
    assert secret["platform"]["password"] == "file-secret"


def test_setup_reads_permission_checked_web_token_file(tmp_path, monkeypatch):
    _config_path, secret_path = _paths(tmp_path, monkeypatch)
    token_file = tmp_path / "web-token"
    token_file.write_text("web-secret\n", encoding="utf-8")
    os.chmod(token_file, 0o600)

    setup.main([*_base_args(), "--web-token-file", str(token_file)])

    _public, secret = load_config_pair(_config_path, secret_path)
    assert secret["web"]["token"] == "web-secret"


def test_setup_rejects_group_readable_password_file(tmp_path, monkeypatch):
    _paths(tmp_path, monkeypatch)
    password_file = tmp_path / "password"
    password_file.write_text("file-secret\n", encoding="utf-8")
    os.chmod(password_file, 0o640)

    with pytest.raises(SystemExit, match="must not be readable"):
        setup.main([*_base_args(), "--password-file", str(password_file)])
