from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CanvasProfile:
    width: int
    height: int
    background_color: str = "black"


def infer_orientation(width: int, height: int) -> str:
    ratio = width / max(1, height)
    if ratio < 0.85:
        return "vertical"
    if ratio > 1.15:
        return "horizontal"
    return "squareish"


def fit_into_canvas(src_w: int, src_h: int, dst_w: int, dst_h: int) -> tuple[int, int, int, int]:
    scale = min(dst_w / src_w, dst_h / src_h)
    out_w = int(src_w * scale)
    out_h = int(src_h * scale)
    x = (dst_w - out_w) // 2
    y = (dst_h - out_h) // 2
    return out_w, out_h, x, y


def subtitle_safe_box(canvas_w: int, canvas_h: int, safe_area: dict) -> dict[str, int]:
    left = int(canvas_w * safe_area.get("left", 0.08))
    right = int(canvas_w * (1 - safe_area.get("right", 0.08)))
    top = int(canvas_h * safe_area.get("top", 0.08))
    bottom = int(canvas_h * (1 - safe_area.get("bottom", 0.15)))
    return {"left": left, "right": right, "top": top, "bottom": bottom}
