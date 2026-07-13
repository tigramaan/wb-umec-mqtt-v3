from umec_agent.config import ModulePolicy
from umec_agent.local_wb import WirenBoardSnapshot, coerce_payload, stable_code


def test_stable_code_normalizes_wb_names():
    assert stable_code("WB-MSW v4 / Temperature") == "wb_msw_v4_temperature"


def test_payload_coercion():
    assert coerce_payload(b"22.5") == 22.5
    assert coerce_payload(b"1") == 1
    assert coerce_payload(b"true") is True
    assert coerce_payload("online") == "online"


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


def test_service_devices_are_discovered_but_not_published_by_default():
    snapshot = WirenBoardSnapshot(ignored_devices=("ignored_virtual_device",), include_virtual_devices=False)
    snapshot.update_topic("/devices/system/meta/driver", "virtual")
    snapshot.update_topic("/devices/system/controls/Uptime/meta/readonly", "true")
    snapshot.update_topic("/devices/system/controls/Uptime", "10")
    snapshot.update_topic("/devices/wbrules/meta/driver", "virtual")
    snapshot.update_topic("/devices/wbrules/controls/Rule engine/meta/readonly", "true")
    snapshot.update_topic("/devices/wbrules/controls/Rule engine", "1")
    snapshot.update_topic("/devices/ignored_virtual_device/controls/Status", "ok")

    assert [device.id for device in snapshot.discovered_devices()] == ["system"]
    assert snapshot.module_devices(ModulePolicy()) == []
    assert [device.id for device in snapshot.module_devices(ModulePolicy(overrides={"system": True}))] == ["system"]
    assert snapshot.module_summaries(ModulePolicy())[0]["type"] == "service"
    assert snapshot.module_summaries(ModulePolicy())[0]["published"] is False
