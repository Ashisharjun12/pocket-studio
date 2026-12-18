import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image, ImageChops, ImageDraw

from app.editing import composite, edit_region, face_boxes, to_png
from app.main import app

PHOTO = Path(__file__).with_name("images.jpg")
OPTIONS = dict(prompt="Blue sky", strength=0.8, size="384x384")


def render_fake(edit):
    patch = Image.new("RGB", (384, 384), "blue")
    return Image.open(BytesIO(composite(edit, to_png(patch))))


class PreservationTests(unittest.TestCase):
    def test_exact_unselected_pixels(self):
        original = Image.new("RGB", (257, 491), "orange")
        mask = Image.new("L", original.size)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((12, 60, 140, 200), fill=255)
        draw.rectangle((70, 100, 110, 150), fill=0)
        edit = edit_region(original, mask, False, **OPTIONS)
        result = render_fake(edit)
        self.assertEqual(result.size, original.size)
        difference = ImageChops.difference(original, result)
        self.assertIsNotNone(difference.getbbox())
        difference.paste((0, 0, 0), mask=mask)
        self.assertIsNone(difference.getbbox())

    @unittest.skipUnless(PHOTO.is_file(), "Local reference photo unavailable")
    def test_reference_face_survives_whole_frame_edit(self):
        with Image.open(PHOTO) as photo:
            original = photo.convert("RGB")
        boxes = face_boxes(original)
        self.assertTrue(any(l <= 110 and t <= 160 and r >= 195 and b >= 265
                            for l, t, r, b in boxes))
        edit = edit_region(original, Image.new("L", original.size, 255), True, **OPTIONS)
        result = render_fake(edit)
        difference = ImageChops.difference(original, result)
        self.assertIsNotNone(difference.getbbox())
        for box in boxes:
            self.assertIsNone(difference.crop(box).getbbox())

    def test_mask_validation(self):
        with TestClient(app) as client, patch("app.editing.face_boxes", return_value=[]):
            for size in [(100, 100), (20, 20)]:
                files = {"image": ("photo.png", to_png(Image.new("RGB", (100, 100)))),
                         "mask": ("mask.png", to_png(Image.new("L", size, 0)))}
                r = client.post("/api/edits", data={"prompt":"winter"}, files=files)
                self.assertEqual(r.status_code, 422, r.text)

    def test_faces_override_selection(self):
        original = Image.new("RGB", (400, 200), "green")
        boxes = [(25, 10, 60, 100), (130, 60, 200, 150)]
        with patch("app.editing.face_boxes", return_value=boxes):
            edit = edit_region(original, Image.new("L", original.size, 255), True, **OPTIONS)
            difference = ImageChops.difference(original, render_fake(edit))
            for box in boxes:
                self.assertIsNone(difference.crop(box).getbbox())
            self.assertIsNotNone(difference.getbbox())
