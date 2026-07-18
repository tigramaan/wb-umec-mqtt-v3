import pytest

from umec_agent.config import ControlPolicy, ControlPolicyEntry, ModulePolicy
from umec_agent.local_wb import (
    SnapshotError,
    WirenBoardSnapshot,
    coerce_payload,
    stable_code,
    wb_error_flags,
    wb_read_error,
)


MISCLASSIFIED_SERVICE_IDS = (
    "alarms",
    "buzzer",
    "codex_exec",
    "codex_patch_service",
    "hwmon",
    "knx",
    "metrics",
    "power_status",
    "system__networks__eth0",
    "system__networks__wlan0",
    "system__wb_cloud_agent__status",
    "wbrules",
)


def add_readonly_control(snapshot, device_id, *, driver=None, device_type=None, name=None):
    if driver is not None:
        snapshot.update_topic(f"/devices/{device_id}/meta/driver", driver)
    if device_type is not None:
        snapshot.update_topic(f"/devices/{device_id}/meta/device_type", device_type)
    if name is not None:
        snapshot.update_topic(f"/devices/{device_id}/meta/name", name)
    snapshot.update_topic(f"/devices/{device_id}/controls/Status/meta/readonly", "true")
    snapshot.update_topic(f"/devices/{device_id}/controls/Status", "1")


def test_stable_code_normalizes_wb_names():
    assert stable_code("WB-MSW v4 / Temperature") == "wb_msw_v4_temperature"


def test_payload_coercion():
    assert coerce_payload(b"22.5") == 22.5
    assert coerce_payload(b"1") == 1
    assert coerce_payload(b"true") is True
    assert coerce_payload("online") == "online"


def test_wb_meta_error_r_is_read_or_device_error_flag():
    # Primary source: Wiren Board MQTT Conventions, "Errors" section:
    # https://github.com/wirenboard/conventions#errors
    assert wb_read_error("r") is True
    assert wb_read_error("rw") is True
    assert wb_read_error("0") is False
    assert wb_read_error("") is False
    assert wb_read_error(1) is True
    assert wb_read_error(True) is True
    assert wb_read_error(False) is False


def test_wb_error_flags_preserve_read_write_and_stale_status():
    assert wb_error_flags("rwp") == {"r", "w", "p"}
    assert wb_error_flags("p") == {"p"}
    assert wb_error_flags("stale") == {"p"}
    assert wb_error_flags("device did not respond") == {"r"}
    assert wb_error_flags(None) == set()


def test_snapshot_accepts_wb_aggregate_json_metadata():
    snapshot = WirenBoardSnapshot()
    snapshot.update_topic(
        "/devices/wb-meter/meta",
        b'{"driver":"wb-mqtt-serial","device_type":"meter","title":{"en":"Meter 7"}}',
        retain=True,
    )
    snapshot.update_topic(
        "/devices/wb-meter/controls/Voltage/meta",
        b'{"type":"voltage","readonly":true}',
        retain=True,
    )
    snapshot.update_topic("/devices/wb-meter/controls/Voltage", b"230.1", retain=True)

    device = snapshot.module_devices()[0]
    assert device.id == "wb-meter"
    assert device.display_name() == "Meter 7"
    assert device.meta["driver"] == "wb-mqtt-serial"
    assert device.controls["Voltage"].control_type == "voltage"
    assert device.controls["Voltage"].has_value is True


@pytest.mark.parametrize("scalar_type", [b"temperature", b"switch", b"pushbutton"])
def test_snapshot_accepts_retained_wb_scalar_control_metadata(scalar_type):
    snapshot = WirenBoardSnapshot()
    snapshot.update_topic(
        "/devices/wb-msw-v4_137/meta",
        b'{"driver":"modbus","title":{"en":"Motion Sensor"}}',
        retain=True,
    )
    snapshot.update_topic(
        "/devices/wb-msw-v4_137/controls/Temperature/meta/title",
        "Room temperature",
        retain=True,
    )
    snapshot.update_topic(
        "/devices/wb-msw-v4_137/controls/Temperature/meta/readonly",
        "false",
        retain=True,
    )
    snapshot.update_topic(
        "/devices/wb-msw-v4_137/controls/Temperature/meta",
        scalar_type,
        retain=True,
    )
    snapshot.update_topic("/devices/wb-msw-v4_137/controls/Temperature", b"24.2", retain=True)

    device = snapshot.module_devices()[0]
    control = device.controls["Temperature"]
    assert device.display_name() == "Motion Sensor"
    assert device.meta["driver"] == "modbus"
    assert control.control_type == scalar_type.decode()
    assert control.meta == {
        "title": "Room temperature",
        "readonly": False,
        "type": scalar_type.decode(),
    }
    summary = snapshot.control_summaries(
        device.id, ControlPolicy(), ModulePolicy()
    )["controls"][0]
    assert summary["name"] == "Room temperature"
    assert summary["type"] == scalar_type.decode()


def test_snapshot_ignores_empty_aggregate_metadata_reset():
    snapshot = WirenBoardSnapshot()
    topic = "/devices/hwmon/controls/Battery Temperature/meta"
    snapshot.update_topic(topic, b'{"type":"temperature","readonly":true}')

    assert snapshot.update_topic(topic, b"") is False
    assert snapshot.devices["hwmon"].controls["Battery Temperature"].meta == {
        "type": "temperature",
        "readonly": True,
    }


def test_snapshot_rejects_malformed_json_control_metadata_without_data_loss():
    snapshot = WirenBoardSnapshot()
    topic = "/devices/wb-msw-v4_137/controls/Temperature/meta"
    snapshot.update_topic(topic, b'{"type":"temperature","readonly":true}')

    with pytest.raises(SnapshotError, match="invalid metadata JSON"):
        snapshot.update_topic(topic, b'{"type":"switch"')

    assert snapshot.devices["wb-msw-v4_137"].controls["Temperature"].meta == {
        "type": "temperature",
        "readonly": True,
    }


def test_snapshot_keeps_device_aggregate_metadata_object_only():
    snapshot = WirenBoardSnapshot()

    with pytest.raises(SnapshotError, match="invalid metadata JSON"):
        snapshot.update_topic("/devices/wb-msw-v4_137/meta", b"WB-MSW v.4")

    assert snapshot.devices == {}


def test_snapshot_collects_physical_device_controls():
    snapshot = WirenBoardSnapshot(ignored_devices=("ignored_virtual_device",), include_virtual_devices=False)
    snapshot.update_topic("/devices/wb-msw-v4_137/meta/name", "WB-MSWv4 #137", ts=100)
    snapshot.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/type", "temperature", ts=100)
    snapshot.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/readonly", "true", ts=100)
    snapshot.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "24.2", ts=100)

    modules = snapshot.module_devices()

    assert len(modules) == 1
    assert modules[0].display_name() == "WB-MSWv4 #137"
    control = modules[0].controls["Temperature"]
    assert control.value == 24.2
    assert control.readonly is True


def test_control_summaries_keep_offline_inventory_and_report_source_time_and_retention():
    snapshot = WirenBoardSnapshot()
    snapshot.update_topic("/devices/wb-msw-v4_137/meta/driver", "modbus", retain=True)
    snapshot.update_topic("/devices/wb-msw-v4_137/meta/error", "r", retain=True)
    snapshot.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/type", "temperature", retain=True)
    snapshot.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "24.2", ts=100, retain=True)
    policy = ControlPolicy(
        devices={"wb-msw-v4_137": {"Temperature": ControlPolicyEntry(selected=False)}}
    )

    summary = snapshot.control_summaries("wb-msw-v4_137", policy, ModulePolicy())

    assert summary["device"]["online"] is False
    assert summary["device"]["published"] is True
    assert [item["id"] for item in summary["controls"]] == ["Temperature"]
    assert summary["controls"][0]["lastSource"] == "wb_retained"
    assert summary["controls"][0]["receivedAt"] == "1970-01-01T00:01:40Z"
    assert summary["controls"][0]["platformRetention"] == "retained_not_deleted"


def test_error_only_physical_modules_remain_discoverable_through_recovery():
    snapshot = WirenBoardSnapshot()
    snapshot.update_topic("/devices/WB-MSWv4/meta/error", "r", retain=True)
    snapshot.update_topic("/devices/wb-modbus-0-0/meta/error", "r", retain=True)

    failed = snapshot.module_devices(ModulePolicy())
    assert [device.id for device in failed] == ["WB-MSWv4", "wb-modbus-0-0"]
    assert all(device.controls == {} for device in failed)
    assert all(device.online == 0 for device in failed)

    snapshot.update_topic("/devices/WB-MSWv4/meta/error", "", retain=True)

    recovered = snapshot.module_devices(ModulePolicy())
    assert [device.id for device in recovered] == ["WB-MSWv4", "wb-modbus-0-0"]
    assert recovered[0].online == 1


def test_service_devices_are_discovered_but_not_published_by_default():
    snapshot = WirenBoardSnapshot(ignored_devices=("ignored_virtual_device",), include_virtual_devices=False)
    snapshot.update_topic("/devices/system/meta/driver", "virtual")
    snapshot.update_topic("/devices/system/controls/Uptime/meta/readonly", "true")
    snapshot.update_topic("/devices/system/controls/Uptime", "10")
    snapshot.update_topic("/devices/wbrules/meta/driver", "virtual")
    snapshot.update_topic("/devices/wbrules/controls/Rule engine/meta/readonly", "true")
    snapshot.update_topic("/devices/wbrules/controls/Rule engine", "1")
    snapshot.update_topic("/devices/ignored_virtual_device/controls/Status", "ok")

    assert [device.id for device in snapshot.discovered_devices()] == ["system", "wbrules"]
    assert snapshot.module_devices(ModulePolicy()) == []
    assert [device.id for device in snapshot.module_devices(ModulePolicy(overrides={"system": True}))] == ["system"]
    assert snapshot.module_summaries(ModulePolicy())[0]["type"] == "service"
    assert snapshot.module_summaries(ModulePolicy())[0]["published"] is False


def test_observed_service_and_virtual_devices_are_not_physical_or_published_by_default():
    snapshot = WirenBoardSnapshot()
    for device_id in MISCLASSIFIED_SERVICE_IDS:
        add_readonly_control(snapshot, device_id, driver="virtual" if device_id == "wbrules" else None)

    summaries = {item["stableId"]: item for item in snapshot.module_summaries(ModulePolicy())}

    assert set(summaries) == set(MISCLASSIFIED_SERVICE_IDS)
    assert all(item["type"] == "service" for item in summaries.values())
    assert all(item["published"] is False for item in summaries.values())
    assert snapshot.module_devices(ModulePolicy()) == []


def test_unknown_or_unstructured_devices_are_other_and_default_off():
    snapshot = WirenBoardSnapshot(include_virtual_devices=True)
    add_readonly_control(snapshot, "unstructured-device")
    add_readonly_control(snapshot, "virtual-scratch", driver="virtual")

    summaries = {item["stableId"]: item for item in snapshot.module_summaries(ModulePolicy())}

    assert summaries["unstructured-device"]["type"] == "other"
    assert summaries["unstructured-device"]["published"] is False
    assert summaries["virtual-scratch"]["type"] == "other"
    assert summaries["virtual-scratch"]["published"] is False


def test_hardware_devices_publish_by_default_and_overrides_win():
    snapshot = WirenBoardSnapshot()
    add_readonly_control(snapshot, "wb-msw-v4_137", name="WB-MSWv4 #137")
    add_readonly_control(snapshot, "wb-gpio")
    add_readonly_control(snapshot, "wb-adc")
    add_readonly_control(snapshot, "serial-relay", driver="modbus")
    add_readonly_control(snapshot, "metrics")

    summaries = {item["stableId"]: item for item in snapshot.module_summaries(ModulePolicy())}

    assert set(summaries) == {"metrics", "serial-relay", "wb-adc", "wb-gpio", "wb-msw-v4_137"}
    assert summaries["metrics"]["type"] == "service"
    assert summaries["metrics"]["published"] is False
    assert all(item["type"] == "physical" for key, item in summaries.items() if key != "metrics")
    assert all(item["published"] is True for key, item in summaries.items() if key != "metrics")
    assert [device.id for device in snapshot.module_devices(ModulePolicy(overrides={"wb-gpio": False}))] == [
        "serial-relay",
        "wb-adc",
        "wb-msw-v4_137",
    ]
    assert [device.id for device in snapshot.module_devices(ModulePolicy(overrides={"metrics": True}))] == [
        "metrics",
        "serial-relay",
        "wb-adc",
        "wb-gpio",
        "wb-msw-v4_137",
    ]
