from umec_agent.config import AgentConfig, LocalMqttConfig, PlatformMqttConfig
from umec_agent.local_wb import WirenBoardSnapshot
from umec_agent.protocol import build_inventory, build_state


def config() -> AgentConfig:
    return AgentConfig(
        local_mqtt=LocalMqttConfig(),
        platform=PlatformMqttConfig(
            host="iot.umec.space",
            tenant="tenant-a",
            device_id="wb-aw4otjo3-v3",
        ),
    )


def snapshot() -> WirenBoardSnapshot:
    snap = WirenBoardSnapshot()
    snap.update_topic("/devices/wb-msw-v4_137/meta/name", "WB-MSWv4 #137", ts=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/type", "temperature", ts=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature/meta/readonly", "true", ts=100)
    snap.update_topic("/devices/wb-msw-v4_137/controls/Temperature", "24.2", ts=100)
    snap.update_topic("/devices/wb-gpio/controls/K1/meta/type", "switch", ts=100)
    snap.update_topic("/devices/wb-gpio/controls/K1/meta/readonly", "false", ts=100)
    snap.update_topic("/devices/wb-gpio/controls/K1", "0", ts=100)
    return snap


def test_inventory_contains_hub_and_child_modules():
    message = build_inventory(config(), snapshot(), message_id=10, now=200)

    assert message["jsonrpc"] == "2.0"
    assert message["method"] == "inventory"
    assert message["params"]["device"]["id"] == "wb-aw4otjo3-v3"
    modules = message["params"]["modules"]
    assert {module["id"] for module in modules} == {
        "wb-aw4otjo3-v3-wb_gpio",
        "wb-aw4otjo3-v3-wb_msw_v4_137",
    }


def test_state_splits_readonly_sensors_and_writable_parameters():
    message = build_state(config(), snapshot(), message_id=11, mode=1, now=200)

    assert message["method"] == "state"
    assert message["params"]["device"]["id"] == "wb-aw4otjo3-v3"
    modules = {module["id"]: module for module in message["params"]["modules"]}
    msw = modules["wb-aw4otjo3-v3-wb_msw_v4_137"]
    gpio = modules["wb-aw4otjo3-v3-wb_gpio"]
    assert msw["sensors"][0]["number"] == 24.2
    assert msw["sensors"][0]["status"] == "ok"
    assert gpio["sensors"][0]["number"] == 0
    assert gpio["parameters"][0]["str"] == "0"
