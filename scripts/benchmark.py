"""Time complete image requests on the running API using the standard library."""
import argparse
import base64
import json
import os
from pathlib import Path
import statistics
import struct
import time
import urllib.error
import urllib.request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Preset ID. Omit to test the server default.")
    parser.add_argument("--size", help="Override the preset size, for example 320x320.")
    parser.add_argument("--steps", type=int)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--output", type=Path, help="Optional folder for sample PNGs")
    parser.add_argument("--prompt", default="A photograph of a red wooden cabin in a pine forest in the morning mist")
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count must be positive")
    url = os.getenv("STUDIO_URL", "http://127.0.0.1:8000").rstrip("/")
    headers = {"Content-Type": "application/json"}
    if key := os.getenv("API_KEY"):
        headers["Authorization"] = f"Bearer {key}"
    settings = {"prompt": args.prompt}
    for field in ("model", "size", "steps"):
        if (value := getattr(args, field)) is not None:
            settings[field] = value
    times = []
    for i in range(args.count):
        settings["seed"] = args.seed + i
        request = urllib.request.Request(
            url + "/v1/images/generations", json.dumps(settings).encode(), headers
        )
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=2460) as response:
                result = json.load(response)
        except urllib.error.HTTPError as error:
            raise SystemExit(f"HTTP {error.code}: {error.read().decode()[:500]}") from error
        png = base64.b64decode(result["data"][0]["b64_json"], validate=True)
        elapsed = time.perf_counter() - start
        if not png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Invalid PNG response")
        w, h = struct.unpack(">II", png[16:24])
        if args.size and args.size != f"{w}x{h}":
            raise ValueError("Unexpected image dimensions")
        times.append(elapsed)
        name = f"{result['model']}-{w}x{h}-{result['seed']}"
        print(f"{name}  {elapsed:.2f}s", flush=True)
        if args.output:
            args.output.mkdir(parents=True, exist_ok=True)
            (args.output / (name + ".png")).write_bytes(png)
    print(f"Median {statistics.median(times):.2f}s | "
          f"Under 60s: {sum(t < 60 for t in times)}/{len(times)}")


if __name__ == "__main__":
    main()
