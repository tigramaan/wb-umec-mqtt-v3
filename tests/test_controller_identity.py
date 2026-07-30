from pathlib import Path

import pytest

from umec_agent.controller_identity import (
    controller_display_name,
    controller_hardware_identity,
    read_controller_display_name,
    read_controller_hardware_identity,
)


def test_controller_display_name_precedence_never_uses_logical_id():
    assert controller_display_name(hostname="wirenboard-AW4OTJO3", model="Wiren Board 8", serial="AW4OTJO3") == "Wiren Board 8 AW4OTJO3"
    assert controller_display_name(hostname="wb-office", model="", serial="") == "wb-office"
    assert controller_display_name(hostname="", model="", serial="dev-9c53c8f6-uuid") == "Wiren Board controller"


def test_read_controller_display_name_from_controller_files(tmp_path: Path):
    hostname = tmp_path / "hostname"
    release = tmp_path / "wb-release"
    serial = tmp_path / "serial"
    hostname.write_text("wirenboard-AW4OTJO3\n", encoding="utf-8")
    release.write_text('PRETTY_NAME="Wiren Board 8"\n', encoding="utf-8")
    serial.write_text("AW4OTJO3\n", encoding="utf-8")

    assert read_controller_display_name(hostname_path=hostname, release_path=release, serial_paths=(serial,)) == "Wiren Board 8 AW4OTJO3"


def test_read_canonical_hardware_identity_from_controller_files(tmp_path: Path):
    hostname = tmp_path / "hostname"
    release = tmp_path / "wb-release"
    serial = tmp_path / "serial"
    hostname.write_text("wirenboard-AW4OTJO3\n", encoding="utf-8")
    release.write_text('PRETTY_NAME="Wiren Board 8"\n', encoding="utf-8")
    serial.write_text("AW4OTJO3\n", encoding="utf-8")

    assert read_controller_hardware_identity(
        hostname_path=hostname,
        release_path=release,
        serial_paths=(serial,),
    ) == {
        "schema": "umec.hardware-identity",
        "version": 1,
        "product": "wirenboard",
        "model": "wb8",
        "hardwareId": "AW4OTJO3",
    }


def test_hardware_identity_rejects_generic_or_malformed_fallbacks():
    with pytest.raises(ValueError, match="hardware_identity_unavailable"):
        controller_hardware_identity(hostname="wirenboard", model="Wiren Board 8", serial="")
    with pytest.raises(ValueError, match="hardware_identity_unavailable"):
        controller_hardware_identity(hostname="bad host", model="Wiren Board 8", serial="bad/id")


def test_hardware_identity_can_use_specific_hostname_without_logical_device_id():
    assert controller_hardware_identity(
        hostname="wirenboard-AW4OTJO3",
        model="8.4",
        serial="",
    ) == {
        "schema": "umec.hardware-identity",
        "version": 1,
        "product": "wirenboard",
        "model": "wb8.4",
        "hardwareId": "wirenboard-AW4OTJO3",
    }
