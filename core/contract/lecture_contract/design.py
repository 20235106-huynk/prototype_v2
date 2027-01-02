"""Kích thước, màu và cỡ chữ của slide. Web đọc cùng file `slide.json`."""

import json
from importlib.resources import files
from typing import Any

SLIDE: dict[str, Any] = json.loads(files(__package__).joinpath("slide.json").read_text("utf-8"))

# Các vùng đặt khối của từng bố cục.
ZONES: dict[str, tuple[str, ...]] = {
    name: tuple(layout["zones"]) for name, layout in SLIDE["layouts"].items()
}
