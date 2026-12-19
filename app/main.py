import base64
import logging
import os
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles

from . import engines
from .chat_model import ACTIVE
from .editing import to_png
from .jobs import Studio
from .profiles import DEFAULT_MODEL, PRESETS
from .schemas import ChatRequest, ImageEdit, ImageRequest
from .uploads import MAX_BYTES, MAX_MASK_BYTES, prepare_edit, prepare_pair

@asynccontextmanager
async def lifespan(app: FastAPI):
    if port := os.getenv("STUDIO_PORT"):
        logging.getLogger("uvicorn.error").info(
            "Pocket Studio UI http://127.0.0.1:%s/  |  API docs http://127.0.0.1:%s/docs",
            port, port,
        )
    yield


app = FastAPI(title="Pocket Studio", version="1.0.0", lifespan=lifespan)
studio = Studio()
bearer = HTTPBearer(auto_error=False)
API_KEY = os.getenv("API_KEY", "")


def authorize(token: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if API_KEY and (not token or not secrets.compare_digest(
        token.credentials.encode(), API_KEY.encode()
    )):
        raise HTTPException(401, "Enter your API key in Settings.", {"WWW-Authenticate": "Bearer"})


api = APIRouter(dependencies=[Depends(authorize)])


@app.middleware("http")
async def limit_uploads(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 12:
            return JSONResponse({"detail": "Content-Length required."}, status_code=411)
        limit = 65536
        path = request.url.path.rstrip("/")
        if path in {"/api/images/combine", "/api/edits", "/v1/images/edits"}:
            limit += 2 * MAX_BYTES
        if path.endswith("/edits"):
            limit += MAX_MASK_BYTES
            if studio.busy:
                return JSONResponse({"detail": "The CPU is busy. Try again shortly."},
                                    status_code=429, headers={"Retry-After": "5"})
        if int(size) > limit:
            return JSONResponse({"detail": "Request exceeds size limit."}, status_code=413)
    return await call_next(request)


@app.get("/health")
async def health(response: Response):
    ready = await engines.ready()
    if not ready:
        response.status_code = 503
    return {
        "ready": ready, "busy": studio.busy, "auth_required": bool(API_KEY),
        "chat_model": {"id": ACTIVE.id, "label": ACTIVE.label},
    }


@app.get("/api/image-presets")
async def image_presets():
    return {"default": DEFAULT_MODEL, "presets": PRESETS}


@api.post("/v1/chat/completions")
async def chat(request: ChatRequest):
    with studio.reserve():
        return await engines.chat(request)


@api.post("/v1/images/generations")
async def image(request: ImageRequest):
    with studio.reserve():
        png, seed = await engines.generate(request)
        return {
            "created": int(time.time()), "seed": seed, "model": request.model,
            "data": [{"b64_json": base64.b64encode(png).decode("ascii")}],
        }


@api.post("/api/jobs", status_code=202)
async def submit(request: ImageRequest):
    return studio.submit(request).info()


@api.post("/api/images/combine", response_class=Response,
          responses={200: {"content": {"image/png": {}}}})
def combine_images(frame=Depends(prepare_pair)):
    """Download the combined PNG without running the image model."""
    return Response(to_png(frame), media_type="image/png", headers={"Cache-Control": "no-store"})


@api.post("/v1/images/edits")
async def edit(request: ImageEdit = Depends(prepare_edit)):
    """Edit white areas of an optional matching PNG mask. Protect detected faces by default.

    A second upload (image2) is combined with image before applying the mask.
    Without a mask, the full frame outside protected faces is editable. Size controls
    inference resolution. The returned PNG retains the original oriented dimensions.
    """
    return await image(request)


@api.post("/api/edits", status_code=202)
async def submit_edit(request: ImageEdit = Depends(prepare_edit)):
    return studio.submit(request).info()


@api.get("/api/jobs/{job_id}")
async def status(job_id: str):
    return studio.get(job_id).info()


@api.get("/api/images/{job_id}", response_class=Response)
async def download(job_id: str):
    job = studio.get(job_id)
    if job.png is None:
        raise HTTPException(409, job.error or "Still rendering.")
    return Response(job.png, media_type="image/png", headers={"Cache-Control": "no-store"})


@api.delete("/api/jobs/{job_id}", status_code=204)
async def delete(job_id: str):
    studio.delete(job_id)


app.include_router(api)


@app.get("/api", include_in_schema=False)
@app.get("/api/jobs", include_in_schema=False)
@app.get("/api/edits", include_in_schema=False)
@app.get("/v1/chat/completions", include_in_schema=False)
@app.get("/v1/images/generations", include_in_schema=False)
@app.get("/v1/images/edits", include_in_schema=False)
async def api_help():
    return RedirectResponse("/docs")


@app.get("/ui", include_in_schema=False)
@app.get("/ui/index.html", include_in_schema=False)
async def ui():
    return RedirectResponse("/")


class StudioFiles(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        # Revalidate cached UI files when the Docker image changes.
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/", StudioFiles(directory=Path(__file__).resolve().parents[1] / "ui", html=True))
