import gzip
import io
import subprocess
import tarfile


def _ar_members(path):
    data = path.read_bytes()
    assert data.startswith(b"!<arch>\n")
    offset = 8
    members = {}
    while offset < len(data):
        header = data[offset : offset + 60]
        name = header[:16].decode("ascii").strip().rstrip("/")
        size = int(header[48:58].decode("ascii").strip())
        offset += 60
        members[name] = data[offset : offset + size]
        offset += size + (size % 2)
    return members


def _tar_names(blob):
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as gz:
        tar_bytes = gz.read()
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tar:
        return {member.name: member for member in tar.getmembers()}


def test_debian_package_content_modes_version_and_reproducibility(tmp_path):
    out = tmp_path / "dist"
    subprocess.run(["python3", "tools/build_deb.py", "--output-dir", str(out)], check=True)
    first = (out / "wb-umec-mqtt-v3-agent_0.1.0_all.deb").read_bytes()
    subprocess.run(["python3", "tools/build_deb.py", "--output-dir", str(out)], check=True)
    deb = out / "wb-umec-mqtt-v3-agent_0.1.0_all.deb"
    assert deb.read_bytes() == first

    members = _ar_members(deb)
    assert set(members) == {"debian-binary", "control.tar.gz", "data.tar.gz"}
    control_members = _tar_names(members["control.tar.gz"])
    data_members = _tar_names(members["data.tar.gz"])
    assert control_members["control"].mode == 0o644
    assert control_members["postinst"].mode == 0o755
    assert data_members["usr/bin/umec-agent"].mode == 0o755
    assert "usr/lib/python3/dist-packages/umec_agent/protocol.py" in data_members
    assert not any("__pycache__" in name or name.endswith(".pyc") for name in data_members)
    control_text = tarfile.open(fileobj=io.BytesIO(gzip.decompress(members["control.tar.gz"]))).extractfile(
        "control"
    ).read().decode("utf-8")
    assert "Version: 0.1.0" in control_text
    assert "python3-paho-mqtt" in control_text
