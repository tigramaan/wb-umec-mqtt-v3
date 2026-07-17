from pathlib import Path

from umec_agent.controller_identity import controller_display_name, read_controller_display_name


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
