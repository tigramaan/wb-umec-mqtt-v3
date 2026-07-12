import json

import pytest

from umec_agent.commands import CommandError, PlatformResponse, extract_p2d_action, parse_platform_payload


def test_accepts_pdf_top_level_commands_with_typed_targets():
    message = {
        "jsonrpc": "2.0",
        "method": "commands",
        "id": 2001,
        "params": {
            "timestamp": 1774966400,
            "modules": [
                {"id": "dev-01", "parameters": [{"code": "brightness", "str": "75"}]},
                {"id": "dev-02", "commands": [{"code": "reset", "args": []}]},
            ],
        },
    }

    action = extract_p2d_action(message)
    assert action.request_id == 2001
    assert [(w.module_id, w.code, w.kind, w.value) for w in action.writes] == [
        ("dev-01", "brightness", "parameter", "75"),
        ("dev-02", "reset", "command", "1"),
    ]


def test_rejects_device_path_duplicate_unknown_sections_and_bad_ids():
    base = {"jsonrpc": "2.0", "method": "commands", "id": 1, "params": {"timestamp": 1}}
    with pytest.raises(CommandError, match="Invalid params"):
        extract_p2d_action({**base, "params": {"timestamp": 1, "device": {"parameters": []}}})
    with pytest.raises(CommandError, match="duplicate"):
        extract_p2d_action(
            {
                **base,
                "params": {
                    "timestamp": 1,
                    "modules": [
                        {
                            "id": "dev",
                            "parameters": [{"code": "relay", "str": "1"}, {"code": "relay", "str": "0"}],
                        }
                    ],
                },
            }
        )
    with pytest.raises(CommandError):
        parse_platform_payload(json.dumps({**base, "id": True}).encode(), ack_enabled=1)
    with pytest.raises(CommandError):
        parse_platform_payload(json.dumps({"jsonrpc": "2.0", "method": "commands", "params": {}}).encode(), ack_enabled=1)


def test_command_argument_and_parameter_shapes_are_strict():
    with pytest.raises(CommandError, match="parameter"):
        extract_p2d_action(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "params": {
                    "timestamp": 1,
                    "modules": [{"id": "dev", "parameters": [{"code": "relay", "flag": 1}]}],
                },
            }
        )
    action = extract_p2d_action(
        {
            "jsonrpc": "2.0",
            "method": "commands",
            "params": {
                "timestamp": 1,
                "modules": [
                    {
                        "id": "dev",
                        "commands": [
                            {"code": "set", "args": [{"code": "a", "str": "1"}, {"code": "b", "str": "2"}]}
                        ],
                    }
                ],
            },
        }
    )
    assert [(arg.code, arg.value) for arg in action.writes[0].args] == [("a", "1"), ("b", "2")]

    with pytest.raises(CommandError, match="duplicate command argument"):
        extract_p2d_action(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "params": {
                    "timestamp": 1,
                    "modules": [{"id": "dev", "commands": [{"code": "set", "args": [{"code": "a", "str": "1"}, {"code": "a", "str": "2"}]}]}],
                },
            }
        )


def test_ack_on_off_and_unsupported_firmware_config():
    assert (
        parse_platform_payload(
            b'{"jsonrpc":"2.0","method":"config","id":7,"params":{"timestamp":1,"ack":{"enabled":0}}}',
            ack_enabled=1,
        ).ack_enabled
        == 0
    )
    assert (
        parse_platform_payload(
            b'{"jsonrpc":"2.0","method":"commands","params":{"timestamp":1,"modules":[{"id":"m","parameters":[{"code":"p","str":"1"}]}]}}',
            ack_enabled=0,
        ).request_id
        is None
    )
    with pytest.raises(CommandError) as err:
        parse_platform_payload(
            b'{"jsonrpc":"2.0","method":"config","id":8,"params":{"timestamp":1,"firmware":{"url":"https://fw"}}}',
            ack_enabled=1,
        )
    assert err.value.code == -32010
    assert err.value.request_id == 8
    with pytest.raises(CommandError) as module_err:
        parse_platform_payload(
            b'{"jsonrpc":"2.0","method":"config","id":9,"params":{"timestamp":1,"modules":[{"id":"m","firmware":{"url":"https://fw"}}]}}',
            ack_enabled=1,
        )
    assert module_err.value.code == -32010
    assert module_err.value.request_id == 9


def test_valid_request_id_is_carried_on_parse_time_errors():
    for payload, code in [
        (b'{"jsonrpc":"2.0","method":"telemetry","id":44,"params":{"timestamp":1}}', -32601),
        (b'{"jsonrpc":"2.0","method":"commands","id":45,"params":{"timestamp":1,"bogus":[]}}', -32602),
        (
            b'{"jsonrpc":"2.0","method":"commands","id":46,"params":{"timestamp":1,"modules":[{"id":"m","parameters":[{"code":"p","str":"1"},{"code":"p","str":"2"}]}]}}',
            -32602,
        ),
    ]:
        with pytest.raises(CommandError) as err:
            parse_platform_payload(payload, ack_enabled=1)
        assert err.value.code == code
        assert err.value.request_id in (44, 45, 46)

    with pytest.raises(CommandError) as invalid_id:
        parse_platform_payload(b'{"jsonrpc":"2.0","method":"telemetry","id":"44","params":{"timestamp":1}}', ack_enabled=1)
    assert invalid_id.value.request_id is None


def test_responses_are_classified_and_invalid_payloads_rejected():
    response = parse_platform_payload(b'{"jsonrpc":"2.0","id":3,"result":{"accepted":1}}', ack_enabled=1)
    assert isinstance(response, PlatformResponse)
    assert response.response_id == 3
    with pytest.raises(CommandError) as parse_err:
        parse_platform_payload(b"{", ack_enabled=1)
    assert parse_err.value.code == -32700
    with pytest.raises(CommandError):
        parse_platform_payload("{}".encode("utf-16"), ack_enabled=1)
