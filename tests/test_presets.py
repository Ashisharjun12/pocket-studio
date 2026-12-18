import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from app import engines, main
from app.profiles import DEFAULT_MODEL, PRESETS
from app.schemas import ImageRequest


class PresetTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(main.app))
        self.enterContext(patch.object(main, "API_KEY", ""))
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.output = Path(folder) / "result.png"

    def test_published_defaults_match_engine(self):
        response = self.client.get("/api/image-presets").json()
        self.assertEqual(response["default"], DEFAULT_MODEL)
        self.assertEqual(set(response["presets"]), set(PRESETS))
        for name, preset in response["presets"].items():
            req = ImageRequest(model=name, prompt="A lake")
            self.assertEqual((req.size, req.steps), (preset["size"], preset["steps"]))
            cmd = engines.image_command(req, self.output, 0)
            self.assertEqual(cmd[cmd.index("--steps")+1], str(req.steps))
            self.assertEqual(cmd[cmd.index("-s")+1], "0")
            self.assertNotIn("--lora-model-dir", cmd)
            self.assertEqual(str(engines.VISION_LCM) in cmd, name in
                             ("realistic-vision-5.1-fast", "realistic-vision-5.1-lcm"))
            self.assertEqual("--vae" in cmd, name in
                             ("realistic-vision-5.1", "realistic-vision-5.1-lcm"))
            self.assertEqual("dpm++2m" in cmd, name == "realistic-vision-5.1")
            self.assertEqual(str(engines.DREAM) in cmd, name == "dreamshaper-8-lcm")

    def test_shared_edit_preset_and_mask(self):
        buf = BytesIO()
        Image.new("RGB", (173, 284), "orange").save(buf, "PNG")
        with patch.object(engines, "generate", AsyncMock(return_value=(b"PNG", 1))) as mock:
            r = self.client.post("/v1/images/edits", data={
                "prompt": "forest", "model": "realistic-vision-5.1-lcm",
                "protect_faces": "false",
            }, files={"image": ("sample.png", buf.getvalue())})
            self.assertEqual(r.status_code, 200, r.text)
            edit = mock.call_args.args[0]
            self.assertEqual(edit.steps, 6)
            cmd = engines.image_command(edit, self.output, 42)
            self.assertIn(str(engines.INPAINT_LCM), cmd)
            self.assertTrue(Path(cmd[cmd.index("--mask")+1]).is_file())
            self.assertEqual(cmd[-1], "forest")

    def test_invalid_profile_and_overrides(self):
        for data in [{"model": "bad"}, {"model":"realistic-vision-5.1", "steps":4},
                     {"model":"dreamshaper-8-lcm", "steps":25},
                     {"prompt":"test <lora:external:1>"}]:
            r = self.client.post("/v1/images/generations", json={"prompt":"trees", **data})
            self.assertEqual(r.status_code, 422, r.text)
