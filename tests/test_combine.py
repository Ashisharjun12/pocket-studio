import unittest
from io import BytesIO
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from PIL import Image, ImageChops, ImageDraw

from app import main
from app.editing import composite, to_png
from app.jobs import Studio


def upload(image):
    return ("photo.png", to_png(image), "image/png")


class CombineTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(main, "API_KEY", ""))
        self.enterContext(patch.object(main, "studio", Studio()))
        self.client = self.enterContext(TestClient(main.app))
        self.files = {
            "image": upload(Image.new("RGB", (201, 100), "red")),
            "image2": upload(Image.new("RGB", (90, 90), "blue")),
        }

    def preview(self, **params):
        response = self.client.post("/api/images/combine", files=self.files, data=params)
        self.assertEqual(response.status_code, 200, response.content[:200])
        self.assertEqual(response.headers["content-type"], "image/png")
        self.assertEqual(response.headers["cache-control"], "no-store")
        return Image.open(BytesIO(response.content))

    def test_split_and_blend(self):
        pair = self.preview()
        self.assertEqual(pair.size, (201, 100))
        self.assertEqual(pair.getpixel((99, 0)), (255, 0, 0))
        self.assertEqual(pair.getpixel((100, 0)), (0, 0, 255))
        self.assertEqual(pair.getpixel((200, 99)), (0, 0, 255))
        blend = self.preview(layout="blend", opacity=50)
        self.assertEqual(blend.getpixel((150, 50)), (127, 0, 128))

    def test_overlay_uses_alpha_and_position(self):
        layer = Image.new("RGBA", (50, 50), "blue")
        layer.putpixel((49, 49), (0, 0, 0, 0))
        self.files["image2"] = upload(layer)
        pair = self.preview(layout="overlay", x=100, y=100, scale=50)
        self.assertEqual(pair.getpixel((150, 50)), (255, 0, 0))
        self.assertEqual(pair.getpixel((151, 50)), (0, 0, 255))
        self.assertEqual(pair.getpixel((200, 99)), (255, 0, 0))

    def test_prompt_edits_match_preview_and_preserve_unpainted_pixels(self):
        settings = {"layout": "overlay", "scale": 80, "x": 100}
        preview = self.preview(**settings)
        mask = Image.new("L", preview.size)
        ImageDraw.Draw(mask).rectangle((80, 0, 140, 99), fill=255)
        self.files["mask"] = upload(mask)
        data = dict(settings, prompt="Green grass", size="256x256")
        with patch("app.editing.face_boxes", return_value=[(90, 10, 105, 25)]) as detect:
            with patch.object(main.engines, "generate", AsyncMock(return_value=(b"fake", 1))) as run:
                for path, status in [("/v1/images/edits", 200), ("/api/edits", 202)]:
                    response = self.client.post(path, files=self.files, data=data)
                    self.assertEqual(response.status_code, status, response.text)
                    edit = run.call_args.args[0]
                    self.assertEqual(edit.prompt, data["prompt"])
                    self.assertIsNone(ImageChops.difference(edit.original, preview).getbbox())
                    self.assertIs(detect.call_args.args[0], edit.original)
                    png = composite(edit, to_png(Image.new("RGB", (256, 256), "green")))
                    result = Image.open(BytesIO(png))
                    self.assertEqual(result.getpixel((99, 15)), preview.getpixel((99, 15)))
                    self.assertEqual(result.getpixel((110, 60)), (0, 128, 0))
                    diff = ImageChops.difference(result, preview)
                    diff.paste((0, 0, 0), mask=mask)
                    self.assertIsNone(diff.getbbox())

    def test_invalid_pair(self):
        for fields in [{"layout": "other"}, {"scale": 0}, {"x": -1}, {"opacity": 101}]:
            response = self.client.post("/api/images/combine", files=self.files, data=fields)
            self.assertEqual(response.status_code, 422)
        for path in ["/api/images/combine", "/v1/images/edits", "/api/edits"]:
            for bad, status in [(b"bad", 422), (b"x" * (8 * 1024 * 1024 + 1), 413)]:
                files = dict(self.files, image2=("bad.png", bad))
                r = self.client.post(path, files=files, data={"prompt": "Sunny sky"})
                self.assertEqual(r.status_code, status, r.text)
