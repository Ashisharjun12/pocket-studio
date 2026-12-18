"""Fetch pinned model files into the shared Docker volume, resuming interrupted downloads."""
import fcntl
import hashlib
import shutil
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from chat_model import ACTIVE
from fuse import fuse

ROOT = Path("/models")
VISION = "SG161222/Realistic_Vision_V5.1_noVAE/resolve/1e9f017a7b1eaefb63a1900ea6c5953d2739fd21/"
FILES = [
    (
        VISION + "Realistic_Vision_V5.1_fp16-no-ema.safetensors",
        "vision.safetensors", 2132625894,
        "99a75a901f4fec732056930a89fa34cf360f6f72d75ce5bf333ddf82adf8dd2a",
    ),
    (
        "latent-consistency/lcm-lora-sdv1-5/resolve/cf2fced511dbe7e26c8d1d397e728fbab875db4b/"
        "pytorch_lora_weights.safetensors",
        "lcm.safetensors", 134621556,
        "8f90d840e075ff588a58e22c6586e2ae9a6f7922996ee6649a7f01072333afe4",
    ),
    (
        "stabilityai/sd-vae-ft-mse-original/resolve/629b3ad3030ce36e15e70c5db7d91df0d60c627f/"
        "vae-ft-mse-840000-ema-pruned.safetensors",
        "vae.safetensors", 334641190,
        "735e4c3a447a3255760d7f86845f09f937809baa529c17370d83e4c3758f3c75",
    ),
    (
        VISION + "Realistic_Vision_V5.1_fp16-no-ema-inpainting.safetensors",
        "inpaint.safetensors", 2132679782,
        "dbcf026dd6498122e239b06fa83a2cecca9e3ce2a39f50bef000594bd2b28ad2",
    ),
    (ACTIVE.source, ACTIVE.filename, ACTIVE.size, ACTIVE.sha256),
    (
        "NishQ1/vora-create-sd15/resolve/990b82c686c3c047df2f1926460b4915773d64c5/taesd.safetensors",
        "taesd.safetensors", 9793292,
        "db169d69145ec4ff064e49d99c95fa05d3eb04ee453de35824a6d0f325513549",
    ),
    (
        "haven-ai-companion/dreamshaper8-lcm-gguf/resolve/56ac67e016b599c1eaf5be04e68980ff6bbdfa32/"
        "DreamShaper8_LCM_q4_0.gguf",
        "image.gguf", 1625373856,
        "a59b01541f145b1f799390922d99eb1182274e05f9e3037b7f627c5577b78866",
    ),
]


def valid(path, size, digest):
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == digest


def fetch(source, name, size, digest):
    dest = ROOT / name
    if valid(dest, size, digest):
        print(f"Verified cached {name}", flush=True)
        return
    part = dest.with_suffix(".part")
    for attempt in range(5):
        try:
            offset = part.stat().st_size if part.exists() else 0
            print(f"Downloading {name} from byte {offset} of {size}", flush=True)
            req = urllib.request.Request("https://huggingface.co/" + source)
            if 0 < offset < size:
                req.add_header("Range", f"bytes={offset}-")
            with urllib.request.urlopen(req, timeout=120) as response:
                with part.open("ab" if response.status == 206 else "wb") as out:
                    shutil.copyfileobj(response, out, 1024 * 1024)
            if not valid(part, size, digest):
                if part.stat().st_size >= size:
                    part.unlink()
                raise OSError("Incomplete download or checksum mismatch")
            part.replace(dest)
            return
        except OSError as error:
            if attempt == 4:
                raise
            print(f"Retrying {name} after {error}", flush=True)
            time.sleep(2 ** attempt)


if __name__ == "__main__":
    # Two simultaneous Compose launches must never write the same .part file.
    with (ROOT / ".setup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with ThreadPoolExecutor(max_workers=3) as pool:
            tasks = [pool.submit(fetch, *spec) for spec in FILES]
            for task in tasks:
                task.result()
        for name in ("vision", "inpaint"):
            fuse(ROOT / f"{name}.safetensors", ROOT / "lcm.safetensors")
