import pytest

from umec_agent.commands import CommandError, extract_command_writes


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
