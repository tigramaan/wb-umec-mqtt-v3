import math

import pytest

from umec_agent.config import AgentConfig, ControlPolicy, ControlPolicyEntry, LocalMqttConfig, PlatformMqttConfig
from umec_agent.local_wb import SnapshotError, WirenBoardSnapshot
from umec_agent.protocol import ProtocolError, StateTracker, build_inventory, build_state


def config(**kwargs):
    return AgentConfig(
        local_mqtt=LocalMqttConfig(),
        platform=PlatformMqttConfig(
            host="iot.umec.space",
            tenant="tenant-a",
            device_id="wb-aw4otjo3-v3",
            tls=False,
        ),
        **kwargs,
    )


def snapshot():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/wb-msw-v4_137/meta/name", "WB-MSWv4 #137", ts=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/type", "temperature", ts=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/readonly", "true", ts=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "24.2", ts=100)
    snap.update_topic("/devices/wb-gpio/controls/K1/meta/type", "switch", ts=100)
    snap.update_topic("/devices/wb-gpio/controls/K1/meta/readonly", "false", ts=100)
    snap.update_topic("/devices/wb-gpio/controls/K1", "0", ts=100)
    snap.update_topic("/devices/wb-gpio/controls/Reboot/meta/type", "pushbutton", ts=100)
    snap.update_topic("/devices/wb-gpio/controls/Reboot/meta/readonly", "false", ts=100)
    return snap


def test_inventory_contains_exact_deviceinfo_and_model_contract():
    message = build_inventory(config(), snapshot(), message_id=10, ack_enabled=1, now=200)
    params = message["params"]

    assert message["jsonrpc"] == "2.0"
    assert message["method"] == "inventory"
    assert params["protocol"] == "mqtt-connector-v3"
    assert params["protocols"] == ["mqtt-connector-v3"]
    assert params["timestamp"] == 200
    assert params["ack"] == {"enabled": 1}
    assert set(params["device"]) == {"id", "modelCode"}
    assert params["device"]["id"] == "wb-aw4otjo3-v3"
    assert {module["id"] for module in params["modules"]} == {"wb-gpio", "wb-msw-v4_137"}
    assert all("name" not in module and "controls" not in module for module in params["modules"])
    assert all("modelCode" in module for module in params["modules"])
    assert next(module for module in params["modules"] if module["id"] == "wb-msw-v4_137")["displayName"] == "WB-MSWv4 #137"
    assert "displayName" not in next(module for module in params["modules"] if module["id"] == "wb-gpio")
    for model in params["models"]:
        assert "modelCode" in model
        assert "vendorCode" not in model
        definition = model["definition"]
        assert set(("sensorsSchema", "parametersSchema", "commandsSchema")).issubset(definition)
        assert definition["metadata"]["capabilities"]["firmwareUpdate"] is False
    root_model = next(model for model in params["models"] if model["modelCode"] == "wirenboard-controller")
    assert root_model["definition"]["commandsSchema"] == {}
    gpio_model = next(model for model in params["models"] if model["modelCode"] == "wb_gpio")
    assert "k1" in gpio_model["definition"]["parametersSchema"]
    assert "reboot" in gpio_model["definition"]["commandsSchema"]
    assert gpio_model["definition"]["commandsSchema"]["reboot"]["metadata"]["args"] == []
    assert gpio_model["definition"]["commandsSchema"]["reboot"]["metadata"]["sourceId"] == "Reboot"
    assert "publishPolicy" not in gpio_model["definition"]["commandsSchema"]["reboot"]["metadata"]


def test_inventory_root_display_name_is_human_and_separate_from_logical_id():
    message = build_inventory(
        config(), snapshot(), message_id=10, now=200,
        controller_display_name="Wiren Board 8 AW4OTJO3",
    )

    assert message["params"]["device"] == {
        "id": "wb-aw4otjo3-v3",
        "modelCode": "wirenboard-controller",
        "displayName": "Wiren Board 8 AW4OTJO3",
    }
    assert message["params"]["device"]["displayName"] != message["params"]["device"]["id"]


def test_inventory_root_display_name_rejects_unsafe_or_overlong_values():
    for value in ("bad/topic", "A" * 129, "bad\x07name", "   "):
        device = build_inventory(config(), snapshot(), message_id=10, controller_display_name=value)["params"]["device"]
        assert "displayName" not in device


def test_inventory_emits_canonical_module_display_names_from_wb_metadata():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/WB-MSWv4/meta/name", "WB-MSW v.4 137", ts=100)
    snap.update_topic("/devices/WB-MSWv4/meta/driver", "modbus", ts=100)
    snap.update_topic("/devices/WB-MSWv4/controls/Temperature/meta/type", "temperature", ts=100)
    snap.update_topic("/devices/WB-MSWv4/controls/Temperature/meta/readonly", "true", ts=100)
    snap.update_topic("/devices/WB-MSWv4/controls/Temperature", "24.2", ts=100)
    snap.update_topic("/devices/wb-modbus-0-0/meta/name", "CHINT DDSU666", ts=100)
    snap.update_topic("/devices/wb-modbus-0-0/meta/driver", "modbus", ts=100)
    snap.update_topic("/devices/wb-modbus-0-0/meta/device_type", "chint-ddsu666", ts=100)
    snap.update_topic("/devices/wb-modbus-0-0/controls/Voltage/meta/type", "voltage", ts=100)
    snap.update_topic("/devices/wb-modbus-0-0/controls/Voltage/meta/readonly", "true", ts=100)
    snap.update_topic("/devices/wb-modbus-0-0/controls/Voltage", "231.5", ts=100)

    modules = {module["id"]: module for module in build_inventory(config(), snap, message_id=1, now=200)["params"]["modules"]}

    assert modules["WB-MSWv4"]["displayName"] == "WB-MSW v.4 137"
    assert modules["WB-MSWv4"]["modelCode"] == "wb_mswv4"
    assert modules["wb-modbus-0-0"]["displayName"] == "CHINT DDSU666"
    assert modules["wb-modbus-0-0"]["modelCode"] == "chint_ddsu666"
    assert "name" not in modules["WB-MSWv4"]
    assert "name" not in modules["wb-modbus-0-0"]


def test_inventory_display_name_is_unicode_safe_bounded_and_omitted_when_unsafe():
    snap = WirenBoardSnapshot()
    fixtures = {
        "unicode-module": "Счетчик 5",
        "blank-module": "   ",
        "unsafe-module": "bad/topic",
        "overlong-module": "A" * 129,
        "control-module": "bad\u0007title",
    }
    for device_id, title in fixtures.items():
        snap.update_topic(f"/devices/{device_id}/meta/name", title, ts=100)
        snap.update_topic(f"/devices/{device_id}/meta/driver", "modbus", ts=100)
        snap.update_topic(f"/devices/{device_id}/controls/Status/meta/readonly", "true", ts=100)
        snap.update_topic(f"/devices/{device_id}/controls/Status", "1", ts=100)

    modules = {module["id"]: module for module in build_inventory(config(), snap, message_id=1, now=200)["params"]["modules"]}

    assert modules["unicode-module"]["displayName"] == "Счетчик 5"
    for device_id in ("blank-module", "unsafe-module", "overlong-module", "control-module"):
        assert modules[device_id]["id"] == device_id
        assert "displayName" not in modules[device_id]


def test_inventory_display_metadata_preserves_stable_ids_and_excludes_sensitive_config():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/wb-modbus-0-0/meta/name", "CHINT DDSU666", ts=100)
    snap.update_topic("/devices/wb-modbus-0-0/meta/driver", "modbus", ts=100)
    snap.update_topic("/devices/wb-modbus-0-0/controls/Voltage/meta/readonly", "true", ts=100)
    snap.update_topic("/devices/wb-modbus-0-0/controls/Voltage", "231.5", ts=100)

    message = build_inventory(
        AgentConfig(
            local_mqtt=LocalMqttConfig(username="local-user", password="local-secret"),
            platform=PlatformMqttConfig(
                host="iot.umec.space",
                tenant="tenant-a",
                device_id="wb-aw4otjo3-v3",
                username="platform-user",
                password="platform-secret",
                tls=False,
            ),
        ),
        snap,
        message_id=1,
        now=200,
    )
    module = message["params"]["modules"][0]
    payload = repr(message)

    assert module["id"] == "wb-modbus-0-0"
    assert module["displayName"] == "CHINT DDSU666"
    assert "local-secret" not in payload
    assert "platform-secret" not in payload
    assert "password" not in payload.lower()
    assert "username" not in payload.lower()


def test_module_local_code_collision_guard_and_equal_codes_in_two_modules():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/dev-a/meta/driver", "modbus")
    snap.update_topic("/devices/dev-b/meta/driver", "modbus")
    snap.update_topic("/devices/dev-a/controls/Relay 1/meta/readonly", "false")
    snap.update_topic("/devices/dev-b/controls/Relay 1/meta/readonly", "false")

    modules = build_inventory(config(), snap, message_id=1)["params"]["modules"]
    assert {module["id"] for module in modules} == {"dev-a", "dev-b"}
    assert snap.command_map()[("dev-a", "relay_1")] == ("dev-a", "Relay 1", "parameter")
    assert snap.command_map()[("dev-b", "relay_1")] == ("dev-b", "Relay 1", "parameter")

    snap.update_topic("/devices/dev-a/controls/Relay-1/meta/readonly", "false")
    with pytest.raises(SnapshotError):
        snap.module_devices()


def test_snapshot_delta_unchanged_omission_error_clear_and_module_recovery():
    snap = snapshot()
    tracker = StateTracker()
    full = build_state(config(), snap, message_id=11, mode=1, tracker=tracker, now=200)

    assert "ack" not in full["params"]
    modules = {module["id"]: module for module in full["params"]["modules"]}
    assert modules["wb-msw-v4_137"]["sensors"] == [{"code": "temperature", "number": 24.2}]
    assert modules["wb-gpio"]["parameters"] == [{"code": "k1", "str": "0"}]

    delta = build_state(config(), snap, message_id=12, mode=0, tracker=tracker, now=210)
    assert delta["params"]["device"] == {"id": "wb-aw4otjo3-v3"}
    assert delta["params"]["modules"] == []

    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "25.0", ts=211)
    changed = build_state(config(), snap, message_id=13, mode=0, tracker=tracker, now=212)
    msw = next(module for module in changed["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["sensors"] == [{"code": "temperature", "number": 25.0}]

    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/error", "1", ts=213)
    active = build_state(config(), snap, message_id=14, mode=0, tracker=tracker, now=214)
    msw = next(module for module in active["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["sensors"] == [{"code": "temperature", "errors": [{"code": "sensor_disconnected", "state": 1}]}]
    assert "errors" not in msw

    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/error", "0", ts=215)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "25.5", ts=216)
    clear = build_state(config(), snap, message_id=15, mode=0, tracker=tracker, now=217)
    msw = next(module for module in clear["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["sensors"] == [
        {"code": "temperature", "number": 25.5, "errors": [{"code": "sensor_disconnected", "state": 0}]}
    ]

    snap.update_topic("/devices/wb-msw-v4_137/meta/error", "1", ts=218)
    offline = build_state(config(), snap, message_id=16, mode=0, tracker=tracker, now=219)
    msw = next(module for module in offline["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["online"] == 0
    assert {"code": "device_failure", "state": 1} in msw["errors"]
    snap.update_topic("/devices/wb-msw-v4_137/meta/error", "0", ts=220)
    recovery = build_state(config(), snap, message_id=17, mode=0, tracker=tracker, now=221)
    msw = next(module for module in recovery["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["online"] == 1
    assert {"code": "device_failure", "state": 0} in msw["errors"]


def test_wb_meta_error_r_marks_module_offline_and_recovers_without_new_datapoint():
    snap = snapshot()
    tracker = StateTracker()
    build_state(config(), snap, message_id=1, mode=1, tracker=tracker, now=200)

    snap.update_topic("/devices/wb-msw-v4_137/meta/error", "r", ts=201)
    offline = build_state(config(), snap, message_id=2, mode=0, tracker=tracker, now=202)
    msw = next(module for module in offline["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["online"] == 0
    assert msw["errors"] == [{"code": "device_failure", "state": 1}]
    assert "sensors" not in msw

    snap.update_topic("/devices/wb-msw-v4_137/meta/error", "", ts=203)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "24.8", ts=204)
    recovery = build_state(config(), snap, message_id=3, mode=0, tracker=tracker, now=205)
    msw = next(module for module in recovery["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["online"] == 1
    assert msw["errors"] == [{"code": "device_failure", "state": 0}]
    assert msw["sensors"] == [{"code": "temperature", "number": 24.8}]


def test_wb_control_error_delta_preserves_retained_last_good_value():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/wb-msw-v4_137/meta/name", "WB-MSWv4 #137", ts=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/type", "temperature", ts=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/readonly", "true", ts=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "23.5", ts=100, retain=True)
    tracker = StateTracker()
    build_state(config(), snap, message_id=1, mode=1, tracker=tracker, now=101)

    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/error", "r", ts=102)
    error = build_state(config(), snap, message_id=2, mode=0, tracker=tracker, now=103)
    msw = next(module for module in error["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["sensors"] == [{"code": "temperature", "errors": [{"code": "sensor_disconnected", "state": 1}]}]

    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/error", "", ts=104)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "23.7", ts=105)
    recovery = build_state(config(), snap, message_id=3, mode=0, tracker=tracker, now=106)
    msw = next(module for module in recovery["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["sensors"] == [
        {"code": "temperature", "number": 23.7, "errors": [{"code": "sensor_disconnected", "state": 0}]}
    ]


def test_numeric_and_boolean_error_payloads_keep_existing_mapping():
    snap = snapshot()
    tracker = StateTracker()
    build_state(config(), snap, message_id=1, mode=1, tracker=tracker, now=200)

    snap.update_topic("/devices/wb-msw-v4_137/meta/error", "1", ts=201)
    numeric_error = build_state(config(), snap, message_id=2, mode=0, tracker=tracker, now=202)
    msw = next(module for module in numeric_error["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["online"] == 0
    assert msw["errors"] == [{"code": "device_failure", "state": 1}]

    snap.update_topic("/devices/wb-msw-v4_137/meta/error", "0", ts=203)
    build_state(config(), snap, message_id=3, mode=0, tracker=tracker, now=204)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/error", "true", ts=205)
    boolean_error = build_state(config(), snap, message_id=4, mode=0, tracker=tracker, now=206)
    msw = next(module for module in boolean_error["params"]["modules"] if module["id"] == "wb-msw-v4_137")
    assert msw["sensors"] == [{"code": "temperature", "errors": [{"code": "sensor_disconnected", "state": 1}]}]


def test_retained_current_value_is_included_without_fabricating_a_change():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/dev/meta/driver", "modbus")
    snap.update_topic("/devices/dev/controls/Temp/meta/type", "temperature")
    snap.update_topic("/devices/dev/controls/Temp", "20.0", ts=100, retain=True)
    tracker = StateTracker()

    full = build_state(config(), snap, message_id=1, mode=1, tracker=tracker, now=101)
    assert full["params"]["modules"][0]["sensors"] == [{"code": "temp", "number": 20.0}]

    snap.update_topic("/devices/dev/controls/Temp", "20.0", ts=102, retain=False)
    delta = build_state(config(), snap, message_id=2, mode=0, tracker=tracker, now=103)
    assert delta["params"]["modules"] == []


def test_full_snapshot_preserves_last_good_value_and_marks_r_and_p_errors():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/dev/meta/driver", "modbus")
    snap.update_topic("/devices/dev/controls/Temp/meta/type", "temperature")
    snap.update_topic("/devices/dev/controls/Temp", "20.0", ts=100, retain=True)
    snap.update_topic("/devices/dev/meta/error", "r", ts=101, retain=True)
    snap.update_topic("/devices/dev/controls/Temp/meta/error", "rp", ts=101, retain=True)

    full = build_state(config(), snap, message_id=1, mode=1, tracker=StateTracker(), now=102)
    module = full["params"]["modules"][0]

    assert full["params"]["timestamp"] == 102
    assert module["online"] == 0
    assert module["errors"] == [{"code": "device_failure", "state": 1}]
    assert module["sensors"] == [
        {
            "code": "temp",
            "number": 20.0,
            "errors": [
                {"code": "sensor_disconnected", "state": 1},
                {"code": "sensor_stale", "state": 1},
            ],
        }
    ]


def test_root_online_is_explicit_and_suppresses_child_online():
    snap = snapshot()
    message = build_state(config(), snap, message_id=1, mode=1, tracker=StateTracker(), root_online=0)
    assert message["params"]["device"] == {"id": "wb-aw4otjo3-v3", "online": 0}
    assert all(module["online"] == 0 for module in message["params"]["modules"])


def test_delta_online_transitions_are_scoped_and_unchanged_modules_omitted():
    snap = snapshot()
    tracker = StateTracker()
    build_state(config(), snap, message_id=1, mode=1, tracker=tracker, root_online=1)

    unchanged = build_state(config(), snap, message_id=2, mode=0, tracker=tracker, root_online=1)
    assert unchanged["params"]["device"] == {"id": "wb-aw4otjo3-v3"}
    assert unchanged["params"]["modules"] == []

    root_down = build_state(config(), snap, message_id=3, mode=0, tracker=tracker, root_online=0)
    assert root_down["params"]["device"] == {"id": "wb-aw4otjo3-v3", "online": 0}
    assert {module["id"]: module["online"] for module in root_down["params"]["modules"]} == {
        "wb-gpio": 0,
        "wb-msw-v4_137": 0,
    }

    root_still_down = build_state(config(), snap, message_id=4, mode=0, tracker=tracker, root_online=0)
    assert root_still_down["params"]["device"] == {"id": "wb-aw4otjo3-v3"}
    assert root_still_down["params"]["modules"] == []


def test_value_guards_for_finite_flag_and_base64():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/dev/meta/driver", "modbus")
    snap.update_topic("/devices/dev/controls/Flag/meta/type", "switch")
    snap.update_topic("/devices/dev/controls/Flag/meta/readonly", "true")
    snap.update_topic("/devices/dev/controls/Flag", "true")
    msg = build_state(config(), snap, message_id=1, mode=1, tracker=StateTracker())
    assert msg["params"]["modules"][0]["sensors"] == [{"code": "flag", "flag": 1}]

    snap.update_topic("/devices/dev/controls/Blob/meta/type", "base64")
    snap.update_topic("/devices/dev/controls/Blob", "QQ==")
    msg = build_state(config(), snap, message_id=2, mode=1, tracker=StateTracker())
    assert {"code": "blob", "base64": "QQ=="} in msg["params"]["modules"][0]["sensors"]

    snap.devices["dev"].controls["Blob"].value = "not base64"
    with pytest.raises(ProtocolError):
        build_state(config(), snap, message_id=3, mode=1, tracker=StateTracker())

    snap.devices["dev"].controls["Blob"].value = "QQ=="
    snap.update_topic("/devices/dev/controls/Bad/meta/type", "temperature")
    snap.update_topic("/devices/dev/controls/Bad", "1")
    snap.devices["dev"].controls["Bad"].value = math.inf
    with pytest.raises(ProtocolError):
        build_state(config(), snap, message_id=4, mode=1, tracker=StateTracker())


def selective_policy(**entries):
    return ControlPolicy(
        devices={
            "wb-msw-v4_137": {
                control_id: ControlPolicyEntry(**settings)
                for control_id, settings in entries.items()
            }
        }
    )


def test_selected_controls_are_authoritative_in_schema_state_errors_and_command_map():
    snap = snapshot()
    snap.update_topic("/devices/wb-msw-v4_137/controls/Hidden/meta/type", "temperature")
    snap.update_topic("/devices/wb-msw-v4_137/controls/Hidden", "99")
    snap.update_topic("/devices/wb-msw-v4_137/controls/Hidden/meta/error", "r")
    policy = ControlPolicy(
        devices={
            "wb-msw-v4_137": {"Hidden": ControlPolicyEntry(selected=False)},
            "wb-gpio": {
                "K1": ControlPolicyEntry(selected=False),
                "Reboot": ControlPolicyEntry(selected=False),
            },
        }
    )
    cfg = config(control_policy=policy)

    inventory = build_inventory(cfg, snap, message_id=1, now=100)
    models = {item["modelCode"]: item["definition"] for item in inventory["params"]["models"]}
    msw_model_code = next(item["modelCode"] for item in inventory["params"]["modules"] if item["id"] == "wb-msw-v4_137")
    gpio_model_code = next(item["modelCode"] for item in inventory["params"]["modules"] if item["id"] == "wb-gpio")
    assert set(models[msw_model_code]["sensorsSchema"]) == {"temperature"}
    assert models[gpio_model_code]["parametersSchema"] == {}
    assert models[gpio_model_code]["commandsSchema"] == {}
    metadata = models[msw_model_code]["sensorsSchema"]["temperature"]["metadata"]
    assert metadata["sourceId"] == "Temperature"
    assert metadata["publishPolicy"] == {"heartbeatSec": 60, "numericMinIntervalSec": 5}

    state = build_state(cfg, snap, message_id=2, mode=1, tracker=StateTracker(), now=100)
    modules = {item["id"]: item for item in state["params"]["modules"]}
    assert modules["wb-msw-v4_137"]["sensors"] == [{"code": "temperature", "number": 24.2}]
    assert "sensor_disconnected" not in repr(state)
    assert "parameters" not in modules["wb-gpio"]
    assert snap.command_map(cfg.module_policy, cfg.control_policy) == {}


def test_published_module_with_zero_selected_controls_keeps_empty_hub_child():
    snap = snapshot()
    policy = ControlPolicy(
        devices={
            "wb-msw-v4_137": {"Temperature": ControlPolicyEntry(selected=False)},
            "wb-gpio": {
                "K1": ControlPolicyEntry(selected=False),
                "Reboot": ControlPolicyEntry(selected=False),
            },
        }
    )
    cfg = config(control_policy=policy)
    inventory = build_inventory(cfg, snap, message_id=1, now=100)
    assert {item["id"] for item in inventory["params"]["modules"]} == {"wb-msw-v4_137", "wb-gpio"}
    module_codes = {item["id"]: item["modelCode"] for item in inventory["params"]["modules"]}
    models = {item["modelCode"]: item["definition"] for item in inventory["params"]["models"]}
    for model_code in module_codes.values():
        assert models[model_code]["sensorsSchema"] == {}
        assert models[model_code]["parametersSchema"] == {}
        assert models[model_code]["commandsSchema"] == {}
    full = build_state(cfg, snap, message_id=2, mode=1, tracker=StateTracker(), now=100)
    assert all(set(module) == {"id", "online", "errors"} for module in full["params"]["modules"])


def test_numeric_changes_are_coalesced_for_five_seconds_then_heartbeat_at_sixty_seconds():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/wb-msw-v4_137/meta/driver", "modbus")
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/type", "temperature")
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "20")
    cfg = config(control_policy=selective_policy(Temperature={"heartbeat_sec": 60}))
    tracker = StateTracker()

    full = build_state(cfg, snap, message_id=1, mode=1, tracker=tracker, now=100)
    assert full["params"]["modules"][0]["sensors"] == [{"code": "temperature", "number": 20}]
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "20.6")
    assert build_state(cfg, snap, message_id=2, mode=0, tracker=tracker, now=101)["params"]["modules"] == []
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "20.9")
    assert build_state(cfg, snap, message_id=3, mode=0, tracker=tracker, now=104)["params"]["modules"] == []
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "21.0")
    assert tracker.numeric_coalescing_due(cfg, snap, 104) is False
    assert tracker.numeric_coalescing_due(cfg, snap, 105) is True
    emitted = build_state(cfg, snap, message_id=4, mode=0, tracker=tracker, now=105)
    assert emitted["params"]["modules"][0]["sensors"] == [{"code": "temperature", "number": 21.0}]
    assert build_state(cfg, snap, message_id=5, mode=0, tracker=tracker, now=164)["params"]["modules"] == []
    heartbeat = build_state(cfg, snap, message_id=6, mode=0, tracker=tracker, now=165)
    assert heartbeat["params"]["modules"][0]["sensors"] == [{"code": "temperature", "number": 21.0}]
    assert heartbeat["params"]["timestamp"] == 165


def test_numeric_threshold_suppresses_small_changes_but_keeps_heartbeat():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/wb-msw-v4_137/meta/driver", "modbus")
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/type", "temperature")
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "20")
    cfg = config(control_policy=selective_policy(Temperature={"heartbeat_sec": 60, "threshold": 1.0}))
    tracker = StateTracker()

    build_state(cfg, snap, message_id=1, mode=1, tracker=tracker, now=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "20.9")
    assert build_state(cfg, snap, message_id=2, mode=0, tracker=tracker, now=106)["params"]["modules"] == []
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "21.0")
    emitted = build_state(cfg, snap, message_id=3, mode=0, tracker=tracker, now=111)
    assert emitted["params"]["modules"][0]["sensors"] == [{"code": "temperature", "number": 21.0}]
    assert build_state(cfg, snap, message_id=4, mode=0, tracker=tracker, now=170)["params"]["modules"] == []
    assert build_state(cfg, snap, message_id=5, mode=0, tracker=tracker, now=171)["params"]["modules"][0]["sensors"] == [{"code": "temperature", "number": 21.0}]


def test_boolean_and_text_controls_emit_on_exact_change_and_heartbeat_without_threshold_metadata():
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/wb-msw-v4_137/meta/driver", "modbus")
    snap.update_topic("/devices/wb-msw-v4_137/controls/Motion/meta/type", "switch")
    snap.update_topic("/devices/wb-msw-v4_137/controls/Motion", "false")
    snap.update_topic("/devices/wb-msw-v4_137/controls/Status/meta/type", "text")
    snap.update_topic("/devices/wb-msw-v4_137/controls/Status", "ok")
    cfg = config(
        control_policy=selective_policy(
            Motion={"heartbeat_sec": 30},
            Status={"heartbeat_sec": 30},
        )
    )
    tracker = StateTracker()
    inventory = build_inventory(cfg, snap, message_id=1, now=100)
    model = next(item for item in inventory["params"]["models"] if item["modelCode"] != "wirenboard-controller")
    for schema in model["definition"]["sensorsSchema"].values():
        assert schema["metadata"]["publishPolicy"] == {"heartbeatSec": 30}

    build_state(cfg, snap, message_id=2, mode=1, tracker=tracker, now=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Motion", "true")
    changed = build_state(cfg, snap, message_id=3, mode=0, tracker=tracker, now=101)
    assert changed["params"]["modules"][0]["sensors"] == [{"code": "motion", "flag": 1}]
    heartbeat = build_state(cfg, snap, message_id=4, mode=0, tracker=tracker, now=131)
    assert {item["code"] for item in heartbeat["params"]["modules"][0]["sensors"]} == {"motion", "status"}


def test_same_native_model_with_different_selected_sets_gets_authoritative_model_schemas():
    snap = WirenBoardSnapshot()
    for device_id in ("dev-a", "dev-b"):
        snap.update_topic(f"/devices/{device_id}/meta/driver", "modbus")
        snap.update_topic(f"/devices/{device_id}/meta/device_type", "shared-model")
        snap.update_topic(f"/devices/{device_id}/controls/One/meta/type", "value")
        snap.update_topic(f"/devices/{device_id}/controls/One", "1")
        snap.update_topic(f"/devices/{device_id}/controls/Two/meta/type", "value")
        snap.update_topic(f"/devices/{device_id}/controls/Two", "2")
    cfg = config(
        control_policy=ControlPolicy(devices={"dev-b": {"Two": ControlPolicyEntry(selected=False)}})
    )
    inventory = build_inventory(cfg, snap, message_id=1, now=100)
    module_codes = {item["id"]: item["modelCode"] for item in inventory["params"]["modules"]}
    assert module_codes["dev-a"] != module_codes["dev-b"]
    models = {item["modelCode"]: item["definition"] for item in inventory["params"]["models"]}
    assert set(models[module_codes["dev-a"]]["sensorsSchema"]) == {"one", "two"}
    assert set(models[module_codes["dev-b"]]["sensorsSchema"]) == {"one"}
