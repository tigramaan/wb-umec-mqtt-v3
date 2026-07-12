from __future__ import annotations

import json
import os
import re
import secrets
import tempfile
from pathlib import Path
from typing import Any


GENERATION_RE = re.compile(r"^[0-9a-f]{32}$")
RETAIN_INACTIVE_GENERATIONS = 3


def load_config_pair(public_path: Path, secret_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    parent = _common_parent(public_path, secret_path)
    pointer_path = _pointer_path(parent, public_path)
    if not pointer_path.exists():
        return _read_json(public_path, required=False), _read_json(secret_path, required=False)

    generation = _read_pointer(pointer_path)
    public_generation, secret_generation = _generation_paths(parent, public_path, generation)
    return _read_json(public_generation, required=True), _read_json(secret_generation, required=True)


def write_config_pair(
    public_path: Path,
    public_payload: dict[str, Any],
    public_mode: int,
    secret_path: Path,
    secret_payload: dict[str, Any],
    secret_mode: int,
    *,
    replace_file: Any | None = None,
) -> None:
    parent = _common_parent(public_path, secret_path)
    parent.mkdir(parents=True, exist_ok=True)
    _fsync_dir(parent)
    generation_dir = _generation_dir(parent, public_path)
    generation_dir.mkdir(mode=0o700, exist_ok=True)
    _fsync_dir(parent)

    _cleanup_inactive_generations(parent, public_path)

    replace = replace_file or os.replace
    generation = _new_generation(generation_dir, public_path)
    public_generation, secret_generation = _generation_paths(parent, public_path, generation)
    temps: list[Path] = []
    original_error: BaseException | None = None
    try:
        public_temp = _stage_json(generation_dir, public_path.name, public_payload, public_mode)
        temps.append(public_temp)
        secret_temp = _stage_json(generation_dir, secret_path.name, secret_payload, secret_mode)
        temps.append(secret_temp)

        replace(public_temp, public_generation)
        temps.remove(public_temp)
        replace(secret_temp, secret_generation)
        temps.remove(secret_temp)
        _fsync_dir(generation_dir)

        pointer_payload = {"generation": generation}
        pointer_temp = _stage_json(parent, _pointer_path(parent, public_path).name, pointer_payload, 0o644)
        temps.append(pointer_temp)
        replace(pointer_temp, _pointer_path(parent, public_path))
        temps.remove(pointer_temp)
        _fsync_dir(parent)
    except BaseException as exc:
        original_error = exc
        raise
    finally:
        cleanup_errors = _remove_temps(temps)
        if cleanup_errors and original_error is None:
            raise cleanup_errors[0]
        if cleanup_errors and original_error is not None:
            for cleanup_error in cleanup_errors:
                original_error.add_note(f"cleanup failed: {cleanup_error}")


def _common_parent(public_path: Path, secret_path: Path) -> Path:
    public_parent = public_path.parent
    secret_parent = secret_path.parent
    if public_parent != secret_parent:
        raise ValueError("public and secret config paths must share one parent directory")
    return public_parent


def _read_json(path: Path, *, required: bool) -> dict[str, Any]:
    if not path.exists():
        if required:
            raise FileNotFoundError(path)
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def _read_pointer(path: Path) -> str:
    payload = _read_json(path, required=True)
    generation = payload.get("generation")
    if not isinstance(generation, str) or not GENERATION_RE.fullmatch(generation):
        raise ValueError(f"{path} contains an unsafe config generation pointer")
    return generation


def _pointer_path(parent: Path, public_path: Path) -> Path:
    return parent / f".{public_path.name}.current"


def _generation_dir(parent: Path, public_path: Path) -> Path:
    return parent / f".{public_path.name}.generations"


def _generation_paths(parent: Path, public_path: Path, generation: str) -> tuple[Path, Path]:
    generation_dir = _generation_dir(parent, public_path)
    return generation_dir / f"{generation}.public.json", generation_dir / f"{generation}.secret.json"


def _new_generation(generation_dir: Path, public_path: Path) -> str:
    for _attempt in range(100):
        generation = secrets.token_hex(16)
        public_generation, secret_generation = _generation_paths(generation_dir.parent, public_path, generation)
        if not public_generation.exists() and not secret_generation.exists():
            return generation
    raise RuntimeError("could not allocate a unique config generation")


def _stage_json(directory: Path, label: str, payload: dict[str, Any], mode: int) -> Path:
    fd, name = tempfile.mkstemp(prefix=f".{label}.", suffix=".tmp", dir=directory)
    temp_path = Path(name)
    original_error: BaseException | None = None
    try:
        os.fchmod(fd, mode)
        data = (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        _write_all(fd, data)
        os.fsync(fd)
    except BaseException as exc:
        original_error = exc
        raise
    finally:
        os.close(fd)
        if original_error is not None:
            cleanup_error = _remove_temp(temp_path)
            if cleanup_error is not None:
                original_error.add_note(f"cleanup failed: {cleanup_error}")
    return temp_path


def _remove_temp(temp_path: Path) -> OSError | None:
    try:
        temp_path.unlink()
    except FileNotFoundError:
        return None
    except OSError as exc:
        return exc
    return None


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    total = 0
    while total < len(view):
        written = os.write(fd, view[total:])
        if written <= 0:
            raise OSError("short config write made no progress")
        total += written


def _fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _cleanup_inactive_generations(parent: Path, public_path: Path) -> None:
    generation_dir = _generation_dir(parent, public_path)
    if not generation_dir.exists():
        return
    pointer_path = _pointer_path(parent, public_path)
    active = _read_pointer(pointer_path) if pointer_path.exists() else None
    generations = sorted(
        {
            path.name.split(".", 1)[0]
            for path in generation_dir.iterdir()
            if path.is_file() and (path.name.endswith(".public.json") or path.name.endswith(".secret.json"))
        },
        key=lambda item: _generation_mtime(generation_dir, item),
        reverse=True,
    )
    inactive = [item for item in generations if item != active]
    for generation in inactive[RETAIN_INACTIVE_GENERATIONS:]:
        if not GENERATION_RE.fullmatch(generation):
            continue
        for path in _generation_paths(parent, public_path, generation):
            try:
                path.unlink()
            except FileNotFoundError:
                pass
    _fsync_dir(generation_dir)


def _generation_mtime(generation_dir: Path, generation: str) -> int:
    latest = 0
    for suffix in ("public", "secret"):
        try:
            latest = max(latest, (generation_dir / f"{generation}.{suffix}.json").stat().st_mtime_ns)
        except FileNotFoundError:
            pass
    return latest


def _remove_temps(temps: list[Path]) -> list[OSError]:
    errors: list[OSError] = []
    for temp in temps:
        try:
            temp.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            errors.append(exc)
    return errors
