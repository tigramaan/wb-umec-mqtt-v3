import pytest

from umec_agent.commands import CommandError, extract_command_writes, extract_p2d_action


def test_extracts_module_parameter_writes():
    message = {
        "jsonrpc": "2.0",
        "method": "commands",
        "params": {
            "modules": [
                {
                    "id": "relay",
                    "parameters": [{"code": "wb_gpio.k1", "flag": 1}],
                }
            ]
        },
    }

    assert extract_command_writes(message) == [("wb_gpio.k1", "1")]


def test_rejects_empty_command_message():
    with pytest.raises(CommandError) as err:
        extract_command_writes({"jsonrpc": "2.0", "method": "commands", "params": {}})

    assert err.value.code == -32602


def test_accepts_config_without_local_writes():
    message = {"jsonrpc": "2.0", "method": "config", "params": {"device": {"ack": {"enabled": 1}}}}

    assert extract_command_writes(message) == []


def test_accepts_pdf_top_level_commands():
    message = {
        "jsonrpc": "2.0",
        "method": "commands",
        "params": {
            "timestamp": 1774966400,
            "parameters": [{"code": "relay01", "str": "1"}],
            "commands": [{"code": "activate", "args": [{"code": "sceneId", "str": "evening"}]}],
            "modules": [{"id": "dev-01", "parameters": [{"code": "brightness", "str": "75"}]}],
        },
    }

    assert extract_command_writes(message) == [
        ("relay01", "1"),
        ("activate", "evening"),
        ("brightness", "75"),
    ]


def test_accepts_pdf_top_level_ack_config():
    message = {"jsonrpc": "2.0", "method": "config", "params": {"timestamp": 1, "ack": {"enabled": 0}}}

    assert extract_p2d_action(message).ack_enabled == 0
