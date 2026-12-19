"""Compose two oriented photographs before masking or running diffusion."""
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Form
from PIL import Image, ImageOps

from .editing import LANCZOS


@dataclass
class Composition:
    layout: Annotated[Literal["side_by_side", "overlay", "blend"], Form()] = "side_by_side"
    scale: Annotated[int, Form(ge=10, le=100)] = 50
    x: Annotated[int, Form(ge=0, le=100)] = 50
    y: Annotated[int, Form(ge=0, le=100)] = 50
    opacity: Annotated[int | None, Form(ge=1, le=100)] = None


def combine(base: Image.Image, layer: Image.Image, options: Composition) -> Image.Image:
    """Use the first photo's dimensions for the preview, edit mask and output."""
    width, height = base.size
    if options.layout == "side_by_side":
        split = width // 2
        result = Image.new("RGB", base.size, "white")
        result.paste(ImageOps.fit(base, (split, height), LANCZOS))
        right = ImageOps.fit(layer, (width - split, height), LANCZOS)
        result.paste(right, (split, 0), right.getchannel("A"))
        return result

    if options.layout == "blend":
        layer = ImageOps.fit(layer, base.size, LANCZOS)
        opacity = options.opacity or 50
    else:
        ratio = min(width / layer.width, height / layer.height) * options.scale / 100
        size = tuple(max(1, round(edge * ratio)) for edge in layer.size)
        layer = layer.resize(size, LANCZOS)
        opacity = options.opacity or 100

    # Position is a percentage of available space so the layer stays in bounds.
    left = round((width - layer.width) * options.x / 100)
    top = round((height - layer.height) * options.y / 100)
    alpha = layer.getchannel("A").point(lambda a: round(a * opacity / 100))
    base.paste(layer, (left, top), alpha)
    return base
