"""The UI and both image APIs share the same CPU presets and validation limits."""
from dataclasses import dataclass
from typing import Literal

ImageSize = Literal["256x256", "320x320", "384x384", "512x512", "384x512", "512x384"]
ImageModel = Literal[
    "realistic-vision-5.1-fast",
    "realistic-vision-5.1-lcm",
    "realistic-vision-5.1",
    "dreamshaper-8-lcm",
]
DEFAULT_MODEL: ImageModel = "realistic-vision-5.1-fast"


@dataclass(frozen=True)
class Preset:
    name: str
    description: str
    size: ImageSize
    steps: int
    min_steps: int = 2
    max_steps: int = 8


PRESETS: dict[ImageModel, Preset] = {
    DEFAULT_MODEL: Preset(
        "Fast photo", "Realistic Vision 5.1 with LCM and the tiny decoder. Optimized for CPU speed.",
        "256x256", 3,
    ),
    "realistic-vision-5.1-lcm": Preset(
        "Realistic", "Realistic Vision 5.1 with LCM and the full VAE. Allow several minutes.",
        "512x512", 6,
    ),
    "realistic-vision-5.1": Preset(
        "Photo quality", "Realistic Vision 5.1 with the full VAE and standard sampling. Slowest on CPU.",
        "512x512", 20, 10, 25,
    ),
    "dreamshaper-8-lcm": Preset(
        "DreamShaper", "DreamShaper 8 LCM with the tiny decoder for artwork and illustrations.",
        "384x384", 4, 1,
    ),
}


def resolve_settings(model: ImageModel, size: ImageSize | None, steps: int | None):
    preset = PRESETS[model]
    if steps is not None and not preset.min_steps <= steps <= preset.max_steps:
        raise ValueError(f"{preset.name} requires {preset.min_steps}–{preset.max_steps} steps.")
    return size or preset.size, steps if steps is not None else preset.steps
