import asyncio
import logging
import os
import secrets
import tempfile
from pathlib import Path

import httpx
from fastapi import HTTPException

from .editing import composite
from .schemas import ChatRequest, ImageEdit, ImageRequest

CHAT_URL = os.getenv("CHAT_URL", "http://127.0.0.1:8080")
MODELS = Path("/models")
DREAM = MODELS / "image.gguf"
VISION = MODELS / "vision.safetensors"
INPAINT = MODELS / "inpaint.safetensors"
TINY = MODELS / "taesd.safetensors"
VAE = MODELS / "vae.safetensors"
VISION_LCM = MODELS / "vision.lcm.safetensors"
INPAINT_LCM = MODELS / "inpaint.lcm.safetensors"
CLI = Path("/opt/sd/sd-cli")
logger = logging.getLogger(__name__)


async def chat(request: ChatRequest) -> dict:
    try:
        async with httpx.AsyncClient(timeout=180, trust_env=False) as client:
            response = await client.post(
                f"{CHAT_URL}/v1/chat/completions", json=request.model_dump()
            )
            if response.status_code in (400, 413):
                raise HTTPException(422, "Chat input rejected. Try a shorter conversation.")
            response.raise_for_status()
            return response.json()
    except httpx.TimeoutException as error:
        raise HTTPException(504, "Chat timed out.") from error
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(503, "Chat engine unavailable.") from error


async def ready() -> bool:
    files = (CLI, DREAM, VISION, INPAINT, TINY, VAE, VISION_LCM, INPAINT_LCM)
    if not all(path.is_file() for path in files):
        return False
    try:
        async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
            return (await client.get(f"{CHAT_URL}/health")).is_success
    except httpx.HTTPError:
        return False


def image_command(request: ImageRequest, output: Path, seed: int) -> list[str]:
    width, height = request.size.split("x")
    dream = request.model == "dreamshaper-8-lcm"
    standard = request.model == "realistic-vision-5.1"
    tiny = dream or request.model == "realistic-vision-5.1-fast"
    if isinstance(request, ImageEdit):
        checkpoint = INPAINT if standard else INPAINT_LCM
    else:
        checkpoint = VISION if standard else VISION_LCM
    args = [
        str(CLI), "--mmap", "-m", str(DREAM if dream else checkpoint),
        "--taesd" if tiny else "--vae", str(TINY if tiny else VAE),
        "--steps", str(request.steps), "-W", width, "-H", height,
        "-s", str(seed), "-t", "4", "-o", str(output),
    ]
    if standard:
        args += ["--sampling-method", "dpm++2m", "--scheduler", "karras",
                 "--cfg-scale", "5", "-n", "cartoon, painting, CGI, blurry, distorted"]
    else:
        args += ["--sampling-method", "lcm", "--cfg-scale", "1"]
    if isinstance(request, ImageEdit):
        source = output.with_name("source.png")
        mask = output.with_name("mask.png")
        source.write_bytes(request.source)
        mask.write_bytes(request.model_mask)
        args += ["--init-img", str(source), "--mask", str(mask),
                 "--strength", str(request.strength)]
    return [*args, "-p", request.prompt]


async def generate(request: ImageRequest) -> tuple[bytes, int]:
    seed = request.seed if request.seed is not None else secrets.randbelow(2**31)
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "image.png"
        args = image_command(request, output, seed)
        process = await asyncio.create_subprocess_exec(
            *args, cwd=folder, stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            timeout = 2400 if request.model == "realistic-vision-5.1" else 600
            await asyncio.wait_for(process.wait(), timeout=timeout)
        except TimeoutError as error:
            raise HTTPException(504, f"Generation exceeded {timeout // 60} minutes.") from error
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        if process.returncode or not output.is_file():
            logger.error("Image engine failed with exit code %s", process.returncode)
            raise HTTPException(502, "Image engine failed. Check the model and CPU support.")
        png = output.read_bytes()
        if isinstance(request, ImageEdit):
            png = await asyncio.to_thread(composite, request, png)
        return png, seed
