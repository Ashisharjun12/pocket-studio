import asyncio
import unittest
from io import BytesIO
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.chat_model import ACTIVE, STANDARD
from app.jobs import Studio


class ApiTests(unittest.TestCase):
    def setUp(self):
        main.studio = Studio()
        self.enterContext(patch.object(main, "API_KEY", ""))
        self.client = self.enterContext(TestClient(main.app))

    def test_ui_and_docs(self):
        self.assertIn("Pocket Studio", self.client.get("/").text)
        for path in ["/", "/app.js", "/reply.js", "/code.css", "/vendor/codemirror/runmode-5.65.20.min.js"]:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            self.assertEqual(response.headers["cache-control"], "no-cache")
        self.assertIn("/v1/chat/completions", self.client.get("/openapi.json").json()["paths"])
        for url in ["/v1/chat/completions", "/api/jobs", "/v1/images/edits", "/ui/index.html"]:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_edits(self):
        source = BytesIO()
        Image.new("RGB", (620, 440), "red").save(source, "JPEG")
        body = {"prompt":"snow", "size":"384x512", "strength":"0.7"}
        files = {"image": ("photo.jpg", source.getvalue(), "image/jpeg")}
        with patch.object(main.engines, "generate", AsyncMock(return_value=(b"png", 1))) as generate:
            for path, code in [("/v1/images/edits", 200), ("/api/edits", 202)]:
                response = self.client.post(path, data=body, files=files)
                self.assertEqual(response.status_code, code, response.text)
                edit = generate.call_args.args[0]
                self.assertEqual(edit.strength, 0.7)
                with Image.open(BytesIO(edit.source)) as normalized:
                    self.assertEqual(normalized.size, (384, 512))
                    self.assertEqual(normalized.format, "PNG")

    def test_invalid_edit(self):
        response = self.client.post("/api/edits", data={"prompt":"winter"},
                                    files={"image": ("fake.png", b"not png", "image/png")})
        self.assertEqual(response.status_code, 422)
        self.assertFalse(main.studio.busy)

    def test_key(self):
        with patch.object(main, "API_KEY", "test-token"):
            for path in ["/api/jobs/123", "/api/images/123"]:
                self.assertEqual(self.client.get(path).status_code, 401)
            response = self.client.get("/api/jobs/123", headers={"Authorization": "Bearer test-token"})
            self.assertEqual(response.status_code, 404)

    def test_validation(self):
        for params in [{"size": "2048x2048"}, {"steps": 9}, {"seed": -1}, {"prompt": " "}, {"n": 2}]:
            r = self.client.post("/v1/images/generations", json={"prompt": "lake", **params})
            self.assertEqual(r.status_code, 422)
        r = self.client.post("/v1/chat/completions", json={"messages": []})
        self.assertEqual(r.status_code, 422)

    def test_chat(self):
        data = {"choices": [{"message": {"role": "assistant", "content": "Hello"}}]}
        with patch.object(main.engines, "chat", AsyncMock(return_value=data)):
            r = self.client.post("/v1/chat/completions", json={"messages": [{"role":"user","content":"Hi"}]})
            self.assertEqual(r.json(), data)
            self.assertFalse(main.studio.busy)

    def test_chat_model_and_legacy_alias(self):
        with patch.object(main.engines, "ready", AsyncMock(return_value=True)):
            info = self.client.get("/health").json()["chat_model"]
        self.assertEqual(info, {"id": ACTIVE.id, "label": ACTIVE.label})
        messages = [{"role": "user", "content": "Keep the original dialogue verbatim."}]
        with patch.object(main.engines, "chat", AsyncMock(return_value={})) as chat:
            for fields in [{}, {"model": ACTIVE.id}, {"model": STANDARD.id}]:
                r = self.client.post("/v1/chat/completions", json={"messages": messages, **fields})
                self.assertEqual(r.status_code, 200)
                request = chat.call_args.args[0]
                self.assertEqual(request.model, ACTIVE.id)
                self.assertEqual(request.model_dump()["messages"], messages)
            r = self.client.post("/v1/chat/completions", json={"messages": messages, "model": "unknown"})
            self.assertEqual(r.status_code, 422)
            self.assertEqual(chat.await_count, 3)

    def test_png_lifecycle(self):
        with patch.object(main.engines, "generate", AsyncMock(return_value=(b"png", 0))):
            req = {"prompt":"lake", "seed":0}
            r = self.client.post("/v1/images/generations", json=req)
            self.assertEqual(r.json()["data"], [{"b64_json":"cG5n"}])
            job = self.client.post("/api/jobs", json=req)
            self.assertEqual(job.status_code, 202)
            job_id = job.json()["id"]
            self.assertEqual(self.client.get(f"/api/jobs/{job_id}").json()["seed"], 0)
            self.assertEqual(self.client.get(f"/api/images/{job_id}").content, b"png")
            self.assertEqual(self.client.delete(f"/api/jobs/{job_id}").status_code, 204)
            self.assertEqual(self.client.get(f"/api/images/{job_id}").status_code, 404)

    def test_busy_and_cancel(self):
        async def pending(request):
            await asyncio.sleep(60)
        with patch.object(main.engines, "generate", pending):
            req = {"prompt":"lake"}
            job_id = self.client.post("/api/jobs", json=req).json()["id"]
            self.assertEqual(self.client.get(f"/api/images/{job_id}").status_code, 409)
            self.assertEqual(self.client.post("/api/jobs", json=req).status_code, 429)
            self.assertEqual(self.client.post("/v1/images/generations", json=req).status_code, 429)
            self.client.delete(f"/api/jobs/{job_id}")
            self.client.get(f"/api/jobs/{job_id}")
            self.assertFalse(main.studio.busy)

    def test_failure_releases_cpu(self):
        with patch.object(main.engines, "generate", AsyncMock(side_effect=RuntimeError("private"))):
            job_id = self.client.post("/api/jobs", json={"prompt":"lake"}).json()["id"]
            r = self.client.get(f"/api/jobs/{job_id}")
            self.assertEqual(r.json()["status"], "failed")
            self.assertNotIn("private", r.text)
            self.assertFalse(main.studio.busy)
