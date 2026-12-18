"""Live smoke test against a running Compose stack. Uses only the Python standard library."""
import argparse
import base64
import json
import os
import struct
import time
import urllib.request
from pathlib import Path


def call(path, data=None):
    headers = {"Content-Type": "application/json"}
    if key := os.getenv("API_KEY"):
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(
        base + path, json.dumps(data).encode() if data else None, headers=headers
    )
    with urllib.request.urlopen(req, timeout=650) as result:
        return json.load(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--size", choices=[256, 384, 512], type=int, default=384)
    args = parser.parse_args()
    base = os.getenv("STUDIO_URL", "http://127.0.0.1:8000")
    assert call("/health")["ready"]
    chat = call("/v1/chat/completions", {
        "messages": [{"role": "user", "content": "What is the capital of Japan?"}],
        "temperature": 0, "max_tokens": 32,
    })
    answer = chat["choices"][0]["message"]["content"]
    assert answer.strip()
    print(chat["model"], answer, flush=True)
    start = time.monotonic()
    image = call("/v1/images/generations", {
        "prompt": "A cozy cabin by a calm lake surrounded by mountains, beautiful sunrise, illustration",
        "seed": 42, "size": f"{args.size}x{args.size}",
    })
    png = base64.b64decode(image["data"][0]["b64_json"], validate=True)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II", png[16:24]) == (args.size, args.size)
    print(f"PNG {args.size}x{args.size}, {len(png)} bytes in {time.monotonic()-start:.1f}s")
    if args.output:
        args.output.write_bytes(png)
