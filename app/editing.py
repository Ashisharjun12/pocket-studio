"""Map a bounded diffusion pass back into an original-resolution photo."""
from io import BytesIO

import cv2
import numpy as np
from fastapi import HTTPException
from PIL import Image, ImageDraw, ImageOps

from .schemas import ImageEdit

cv2.setNumThreads(1)
LANCZOS = Image.Resampling.LANCZOS


def face_boxes(photo: Image.Image) -> list[tuple[int, int, int, int]]:
    """Run YuNet twice to cover large portraits and smaller faces in groups."""
    boxes = []
    for edge in (320, 768):
        thumb = ImageOps.contain(photo, (edge, edge), method=LANCZOS)
        detector = cv2.FaceDetectorYN.create("/opt/yunet.onnx", "", thumb.size, 0.65)
        _, faces = detector.detect(cv2.cvtColor(np.asarray(thumb), cv2.COLOR_RGB2BGR))
        if faces is None:
            continue
        sx, sy = photo.width / thumb.width, photo.height / thumb.height
        for x, y, w, h, *_ in faces:
            boxes.append((
                int((x - 0.25*w)*sx), int((y - 0.45*h)*sy),
                int((x + 1.25*w)*sx), int((y + 1.18*h)*sy),
            ))
    return boxes


def to_png(image: Image.Image) -> bytes:
    output = BytesIO()
    image.save(output, "PNG", compress_level=2)
    return output.getvalue()


def edit_region(photo: Image.Image, mask: Image.Image, protect_faces: bool, **options) -> ImageEdit:
    if protect_faces:
        draw = ImageDraw.Draw(mask)
        for box in face_boxes(photo):
            draw.rectangle(box, fill=0)

    bounds = mask.getbbox()
    if not bounds:
        raise HTTPException(422, "Paint an area outside the protected faces to edit.")
    left, top, right, bottom = bounds
    # Include some surrounding context but spend the model resolution on the selection.
    margin = max(24, round(max(right-left, bottom-top) * 0.3))
    region = (max(0, left-margin), max(0, top-margin),
              min(photo.width, right+margin), min(photo.height, bottom+margin))
    patch = photo.crop(region)
    alpha = mask.crop(region)
    width, height = map(int, options["size"].split("x"))
    scaled = ImageOps.contain(patch, (width, height), method=LANCZOS)
    x, y = (width-scaled.width)//2, (height-scaled.height)//2
    content = (x, y, x+scaled.width, y+scaled.height)
    padded = cv2.copyMakeBorder(np.asarray(scaled), y, height-content[3],
                                x, width-content[2], cv2.BORDER_REPLICATE)
    model_mask = Image.new("L", (width, height), 0)
    model_mask.paste(alpha.resize(scaled.size, Image.Resampling.NEAREST), (x, y))
    if not model_mask.getbbox():
        raise HTTPException(422, "Select a larger area or increase the working resolution.")

    # Soften seams only INSIDE the selection. Original zeroes must stay zero.
    if alpha.getextrema()[0] == 0:
        distance = cv2.distanceTransform(np.asarray(alpha), cv2.DIST_L2, 5)
        radius = min(max(3, min(alpha.size) * 0.045), float(distance.max()) * 0.85)
        distance *= 255 / radius
        np.minimum(distance, 255, out=distance)
        alpha = Image.fromarray(distance.astype(np.uint8))
    return ImageEdit(**options, source=to_png(Image.fromarray(padded)),
                     model_mask=to_png(model_mask), original=photo, alpha=alpha,
                     region=region, content=content)


def composite(edit: ImageEdit, generated: bytes) -> bytes:
    """Only the original-resolution alpha mask can authorize a changed pixel."""
    with Image.open(BytesIO(generated)) as output:
        patch = output.crop(edit.content).convert("RGB").resize(edit.alpha.size, LANCZOS)
    result = edit.original.copy()
    result.paste(patch, edit.region, edit.alpha)
    return to_png(result)
