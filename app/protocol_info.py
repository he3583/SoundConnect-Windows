"""Sony model/colour to local product-image mapping.

Sony resolves images by model name and model colour, not by serial number.
Product artwork belongs to Sony; no cloud account or API key is needed here.
"""

from pathlib import Path

from .design import asset_path


COLOURS = {
    0x00: ("black", "黑色"), 0x01: ("black", "黑色"),
    0x02: ("silver", "银色"), 0x03: ("silver", "银色"),
    0x04: ("red", "红色"), 0x05: ("blue", "蓝色"),
    0x06: ("pink", "粉色"), 0x07: ("yellow", "黄色"),
    0x08: ("green", "绿色"), 0x09: ("grey", "灰色"),
    0x0A: ("gold", "金色"), 0x0B: ("cream", "米色"),
    0x0C: ("orange", "橙色"), 0x0D: ("cream", "奶油色"),
}


def product_image(model: str, colour: int | None) -> str | None:
    """Return a local official product image for this exact model/colour."""
    key = model.strip().lower().replace(" ", "")
    filename = COLOURS.get(colour, COLOURS[0])[0]
    if key == "wh-1000xm6":
        path = asset_path("headphones", f"wh1000xm6_{filename}_3q.png")
        return path if Path(path).is_file() else None
    return None
