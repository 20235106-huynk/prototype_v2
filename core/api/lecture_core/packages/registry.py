import json
import logging
import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from importlib.metadata import EntryPoint, entry_points
from pathlib import Path

from lecture_contract import CONTRACT_VERSION, Package

log = logging.getLogger(__name__)

GROUP = "lecture_core.packages"


@dataclass(frozen=True)
class Packages:
    on: Mapping[str, Package] = field(default_factory=dict)
    # Package bị tắt và lý do, cho quản trị viên đọc.
    off: Mapping[str, str] = field(default_factory=dict)


class Unusable(Exception):
    """Lý do tắt một package."""


def read_web_packages(path: Path | None) -> dict[str, str] | None:
    """Danh sách mã và phiên bản mà bước build web đã ghi. None: không so."""
    if path is None:
        return None
    listed: dict[str, str] = json.loads(path.read_text("utf-8"))
    return listed


def _load(
    entry: EntryPoint, environment: Mapping[str, str], web: Mapping[str, str] | None
) -> Package:
    try:
        package = entry.load()
    # Package hỏng kiểu gì cũng không được kéo core theo, kể cả khi nó gọi sys.exit.
    except (Exception, SystemExit) as error:
        raise Unusable(f"không nạp được: {type(error).__name__}: {error}") from error
    if not isinstance(package, Package):
        raise Unusable("entry point không trỏ tới một Package của hợp đồng")
    manifest = package.manifest
    if manifest.contract_version != CONTRACT_VERSION:
        raise Unusable(
            f"viết theo hợp đồng phiên bản {manifest.contract_version}, "
            f"core đang dùng {CONTRACT_VERSION}"
        )
    if manifest.id != entry.name:
        raise Unusable(f"mã trong bản khai là {manifest.id}, khác tên entry point")
    types = [block.name for block in package.blocks]
    if wrong := [name for name in types if not name.startswith(f"{manifest.id}.")]:
        raise Unusable(f"tên khối phải bắt đầu bằng {manifest.id}.: {', '.join(wrong)}")
    if len(set(types)) != len(types):
        raise Unusable("có hai khối trùng tên")
    names = [f"{manifest.id.upper()}_{item.name}" for item in manifest.settings if item.required]
    if missing := [name for name in names if not environment.get(name)]:
        raise Unusable(f"chưa đặt {', '.join(missing)}")
    if web is not None:
        if manifest.id not in web:
            raise Unusable("web được build không có package này")
        if web[manifest.id] != manifest.version:
            raise Unusable(f"máy chủ có bản {manifest.version}, web có bản {web[manifest.id]}")
    return package


def load_packages(
    entries: Iterable[EntryPoint] | None = None,
    environment: Mapping[str, str] | None = None,
    web: Mapping[str, str] | None = None,
) -> Packages:
    """Nạp từng package riêng rẽ: một cái hỏng thì chỉ cái đó bị tắt."""
    found = sorted(entry_points(group=GROUP) if entries is None else entries)
    environment = os.environ if environment is None else environment
    on: dict[str, Package] = {}
    off: dict[str, str] = {}
    for entry in found:
        if entry.name in on or entry.name in off:
            on.pop(entry.name, None)
            off[entry.name] = "có hai package cùng mã"
            continue
        try:
            on[entry.name] = _load(entry, environment, web)
        except Unusable as reason:
            off[entry.name] = str(reason)
    for name in sorted((web or {}).keys() - on.keys() - off.keys()):
        off[name] = "web có package này nhưng máy chủ không cài"
    for name, why in off.items():
        log.error("Package %s bị tắt: %s", name, why)
    return Packages(on, off)
