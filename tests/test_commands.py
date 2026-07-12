import json

import pytest

from umec_agent.commands import (
    MAX_CODE_LENGTH,
    MAX_ENTRIES,
    MAX_TARGET_ID_LENGTH,
    MAX_TEXT_LENGTH,
    CommandError,
    PlatformResponse,
    extract_p2d_action,
    parse_platform_message,
    parse_platform_payload,
)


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


def test_p2d_command_field_boundaries_are_enforced_before_write_construction():
    module_id = "m" * MAX_TARGET_ID_LENGTH
    code = "c" * MAX_CODE_LENGTH
    value = "v" * MAX_TEXT_LENGTH
    arg_code = "a" * MAX_CODE_LENGTH
    arg_value = "b" * MAX_TEXT_LENGTH

    action = extract_p2d_action(
        {
            "jsonrpc": "2.0",
            "method": "commands",
            "id": 70,
            "params": {
                "timestamp": 1,
                "modules": [
                    {
                        "id": module_id,
                        "parameters": [{"code": code, "str": value}],
                        "commands": [{"code": code[::-1], "args": [{"code": arg_code, "str": arg_value}]}],
                    }
                ],
            },
        }
    )

    parameter, command = action.writes
    assert parameter.module_id == module_id
    assert parameter.code == code
    assert parameter.value == value
    assert command.code == code[::-1]
    assert command.args[0].code == arg_code
    assert command.args[0].value == arg_value

    cases = [
        ("module id", {"id": "m" * (MAX_TARGET_ID_LENGTH + 1), "parameters": [{"code": "p", "str": "1"}]}),
        ("parameter code", {"id": "m", "parameters": [{"code": "p" * (MAX_CODE_LENGTH + 1), "str": "1"}]}),
        ("parameter value", {"id": "m", "parameters": [{"code": "p", "str": "v" * (MAX_TEXT_LENGTH + 1)}]}),
        ("command code", {"id": "m", "commands": [{"code": "c" * (MAX_CODE_LENGTH + 1), "args": []}]}),
        (
            "argument code",
            {"id": "m", "commands": [{"code": "c", "args": [{"code": "a" * (MAX_CODE_LENGTH + 1), "str": "1"}]}]},
        ),
        (
            "argument value",
            {"id": "m", "commands": [{"code": "c", "args": [{"code": "a", "str": "v" * (MAX_TEXT_LENGTH + 1)}]}]},
        ),
    ]
    for _field, module in cases:
        with pytest.raises(CommandError) as err:
            extract_p2d_action(
                {
                    "jsonrpc": "2.0",
                    "method": "commands",
                    "id": 71,
                    "params": {"timestamp": 1, "modules": [module]},
                }
            )
        assert err.value.code == -32602
        assert err.value.message == "Invalid params"
        assert err.value.request_id == 71


def test_firmware_field_boundaries_are_validated_before_unsupported_mode():
    boundary_firmware = {
        "url": "u" * MAX_TEXT_LENGTH,
        "hash": "h" * MAX_TEXT_LENGTH,
    }
    with pytest.raises(CommandError) as unsupported:
        parse_platform_message(
            {
                "jsonrpc": "2.0",
                "method": "config",
                "id": 72,
                "params": {"timestamp": 1, "firmware": boundary_firmware},
            },
            ack_enabled=1,
        )
    assert unsupported.value.code == -32010
    assert unsupported.value.request_id == 72

    cases = [
        {"firmware": {"url": "u" * (MAX_TEXT_LENGTH + 1)}},
        {"firmware": {"url": "u", "hash": "h" * (MAX_TEXT_LENGTH + 1)}},
        {"modules": [{"id": "m" * (MAX_TARGET_ID_LENGTH + 1), "firmware": {"url": "u"}}]},
        {"modules": [{"id": "m", "firmware": {"url": "u" * (MAX_TEXT_LENGTH + 1)}}]},
        {"modules": [{"id": "m", "firmware": {"url": "u", "hash": "h" * (MAX_TEXT_LENGTH + 1)}}]},
    ]
    for params in cases:
        with pytest.raises(CommandError) as err:
            parse_platform_message(
                {"jsonrpc": "2.0", "method": "config", "id": 73, "params": {"timestamp": 1, **params}},
                ack_enabled=1,
            )
        assert err.value.code == -32602
        assert err.value.message == "Invalid params"
        assert err.value.request_id == 73


def test_command_and_argument_counts_share_configured_entry_limit():
    commands = [{"code": f"c{i}", "args": []} for i in range(MAX_ENTRIES)]
    action = parse_platform_message(
        {
            "jsonrpc": "2.0",
            "method": "commands",
            "id": 74,
            "params": {"timestamp": 1, "modules": [{"id": "m", "commands": commands}]},
        },
        ack_enabled=1,
        max_entries=MAX_ENTRIES,
    )
    assert len(action.writes) == MAX_ENTRIES

    with pytest.raises(CommandError) as command_count:
        parse_platform_message(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "id": 75,
                "params": {"timestamp": 1, "modules": [{"id": "m", "commands": [*commands, {"code": "over", "args": []}]}]},
            },
            ack_enabled=1,
            max_entries=MAX_ENTRIES,
        )
    assert command_count.value.code == -32602
    assert command_count.value.message == "too many command entries"
    assert command_count.value.request_id == 75

    args = [{"code": f"a{i}", "str": "1"} for i in range(MAX_ENTRIES)]
    action = parse_platform_message(
        {
            "jsonrpc": "2.0",
            "method": "commands",
            "id": 76,
            "params": {"timestamp": 1, "modules": [{"id": "m", "commands": [{"code": "set", "args": args}]}]},
        },
        ack_enabled=1,
        max_entries=MAX_ENTRIES,
    )
    assert len(action.writes[0].args) == MAX_ENTRIES

    with pytest.raises(CommandError) as arg_count:
        parse_platform_message(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "id": 77,
                "params": {
                    "timestamp": 1,
                    "modules": [
                        {
                            "id": "m",
                            "commands": [{"code": "set", "args": [*args, {"code": "over", "str": "1"}]}],
                        }
                    ],
                },
            },
            ack_enabled=1,
            max_entries=MAX_ENTRIES,
        )
    assert arg_count.value.code == -32602
    assert arg_count.value.message == "too many command arguments"
    assert arg_count.value.request_id == 77
