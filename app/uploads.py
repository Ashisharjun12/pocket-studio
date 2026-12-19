"""Validate uploaded images and give the native engine a bounded, metadata-free PNG."""
from typing import Annotated

from fastapi import Depends, Form, HTTPException, UploadFile
from PIL import Image, ImageOps

from .combine import Composition, combine
from .editing import edit_region
from .profiles import DEFAULT_MODEL, ImageModel, ImageSize, resolve_settings
from .schemas import ImageEdit

MAX_BYTES = 8 * 1024 * 1024
MAX_MASK_BYTES = 2 * 1024 * 1024


def load_photo(image: UploadFile, mode: str) -> Image.Image:
    if image.size is None or image.size > MAX_BYTES:
        raise HTTPException(413, "Each image must be at most 8 MiB.")
    try:
        with Image.open(image.file, formats=("PNG", "JPEG", "WEBP")) as source:
            if source.width * source.height > 16_000_000:
                raise HTTPException(413, "Choose an image of at most 16 megapixels.")
            if min(source.size) < 16 or max(source.size) > min(source.size) * 32:
                raise HTTPException(422, "Choose a photo with a less extreme aspect ratio.")
            frame = ImageOps.exif_transpose(source).convert(mode)
            frame.info.clear()
            return frame
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise HTTPException(422, "Upload a valid PNG, JPEG or WebP image.") from error


def prepare_pair(image: UploadFile, image2: UploadFile,
                 composition: Annotated[Composition, Depends()]) -> Image.Image:
    return combine(load_photo(image, "RGB"), load_photo(image2, "RGBA"), composition)


def prepare_edit(
    image: UploadFile,
    prompt: Annotated[str, Form(min_length=1, max_length=600)],
    composition: Annotated[Composition, Depends()],
    image2: UploadFile | None = None,
    model: Annotated[ImageModel, Form()] = DEFAULT_MODEL,
    size: Annotated[ImageSize | None, Form()] = None,
    steps: Annotated[int | None, Form(ge=2, le=25)] = None,
    seed: Annotated[int | None, Form(ge=0, le=2147483647)] = None,
    strength: Annotated[float, Form(ge=0.1, le=0.95)] = 0.4,
    mask: UploadFile | None = None,
    protect_faces: Annotated[bool, Form()] = True,
) -> ImageEdit:
    if not prompt.strip() or "\x00" in prompt or "<lora:" in prompt.lower():
        raise HTTPException(422, "Describe the desired image.")
    try:
        size, steps = resolve_settings(model, size, steps)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    if mask and (mask.size is None or mask.size > MAX_MASK_BYTES):
        raise HTTPException(413, "Mask must be at most 2 MiB.")
    frame = (prepare_pair(image, image2, composition) if image2 is not None
             else load_photo(image, "RGB"))
    try:
        if mask:
            with Image.open(mask.file, formats=("PNG",)) as selection:
                if selection.size != frame.size:
                    raise HTTPException(422, "Use a PNG mask matching the oriented photo dimensions.")
                allowed = selection.convert("L").point(lambda value: 255 if value >= 128 else 0)
        else:
            allowed = Image.new("L", frame.size, 255)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise HTTPException(422, "Use a valid PNG mask.") from error
    return edit_region(frame, allowed, protect_faces, model=model, prompt=prompt, size=size,
                       steps=steps, seed=seed, strength=strength)
