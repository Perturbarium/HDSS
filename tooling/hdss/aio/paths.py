from __future__ import annotations

from pathlib import Path


def min_aio_path(aio_path: Path) -> Path:
    """``web_chat.aio`` → ``web_chat.min.aio``."""
    name = aio_path.name
    if name.endswith(".min.aio"):
        return aio_path
    if name.endswith(".aio"):
        base = name[:-4]
        return aio_path.with_name(f"{base}.min.aio")
    return aio_path.parent / f"{aio_path.name}.min.aio"


def source_aio_from_min(min_aio_path: Path) -> Path:
    """``web_chat.min.aio`` → ``web_chat.aio``."""
    name = min_aio_path.name
    if name.endswith(".min.aio"):
        base = name[:-len(".min.aio")]
        return min_aio_path.with_name(f"{base}.aio")
    return min_aio_path


def is_min_aio(aio_path: Path) -> bool:
    return aio_path.name.endswith(".min.aio")


def paired_map_path(aio_path: Path) -> Path:
    """Map for ``*.min.aio`` is ``*.map`` (not ``*.min.map``)."""
    name = aio_path.name
    if name.endswith(".min.aio"):
        base = name[:-len(".min.aio")]
        return aio_path.with_name(f"{base}.map")
    return aio_path.with_suffix(".map")
